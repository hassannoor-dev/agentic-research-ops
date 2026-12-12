import asyncio
import json
import os
import sys
from pathlib import Path
from dotenv import load_dotenv
from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from mcp import Client, StdioServerParameters
from mcp import types as mcp_types
from pydantic import BaseModel, Field

BASE_DIR = Path(__file__).parent
load_dotenv(BASE_DIR / ".env")

MODEL_CHAIN = [
    "gemini-3.5-flash-lite",
    "gemini-3.8-flash",
    "gemini-4-hydrogen",
]
MCP_SCRIPT = BASE_DIR / "mcp_server.py"


class ResearchReport(BaseModel):
    goal: str = Field(description="The original research or operations goal requested")
    executive_summary: str = Field(description="Concise high-level synthesis of findings")
    key_findings: list[str] = Field(description="Verified insights saved during the run")
    action_items: list[str] = Field(description="Prioritized next steps created during the run")
    tools_executed: list[str] = Field(description="Ordered trace of MCP tools called by the agent")


def mcp_tools_to_gemini_declarations(
    mcp_tools: list[mcp_types.Tool],
) -> list[types.FunctionDeclaration]:
    declarations: list[types.FunctionDeclaration] = []
    for tool in mcp_tools:
        declarations.append(
            types.FunctionDeclaration(
                name=tool.name,
                description=tool.description or "",
                parameters_json_schema=tool.input_schema,
            )
        )
    return declarations


async def generate_with_fallback(
    client: genai.Client,
    contents: list[types.Content],
    config: types.GenerateContentConfig,
) -> types.GenerateContentResponse:
    last_error: Exception | None = None
    for model_name in MODEL_CHAIN:
        for attempt in range(2):
            try:
                return await client.aio.models.generate_content(
                    model=model_name,
                    contents=contents,
                    config=config,
                )
            except genai_errors.APIError as exc:
                last_error = exc
                if exc.code in (429, 503):
                    await asyncio.sleep(1.5 * (attempt + 1))
                    continue
                raise
    raise RuntimeError(f"All fallback models unavailable: {last_error}") from last_error


async def run_autonomous_agent(goal: str, max_steps: int = 8) -> ResearchReport:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY is missing from .env.")

    server_params = StdioServerParameters(
        command=sys.executable,
        args=[str(MCP_SCRIPT)],
    )

    tools_trace: list[str] = []

    async with Client(server_params) as session:
        tools_response = await session.list_tools()
        gemini_decls = mcp_tools_to_gemini_declarations(tools_response.tools)
        gemini_tools: types.ToolListUnion = [
            types.Tool(function_declarations=gemini_decls)
        ]

        client = genai.Client(api_key=api_key)
        try:
            system_prompt = (
                "You are an autonomous AI Research & Operations Agent. "
                "Use the available MCP tools to inspect existing findings, save new structured "
                "findings (`save_finding`), and create prioritized action items (`create_action_item`) "
                "to fulfill the user's goal thoroughly before finishing."
            )

            contents: list[types.Content] = [
                types.Content(
                    role="user",
                    parts=[types.Part.from_text(text=f"Goal: {goal}")],
                )
            ]

            for _ in range(max_steps):
                response = await generate_with_fallback(
                    client=client,
                    contents=contents,
                    config=types.GenerateContentConfig(
                        system_instruction=system_prompt,
                        tools=gemini_tools,
                    ),
                )

                if not response.candidates or not response.candidates[0].content:
                    break

                contents.append(response.candidates[0].content)

                if not response.function_calls:
                    break

                tool_response_parts: list[types.Part] = []
                for fn_call in response.function_calls:
                    fn_name = fn_call.name
                    if not fn_name:
                        continue

                    fn_args = dict(fn_call.args or {})
                    tools_trace.append(f"{fn_name}({json.dumps(fn_args)})")

                    mcp_result = await session.call_tool(fn_name, arguments=fn_args)
                    result_text = "\n".join(
                        block.text
                        for block in mcp_result.content
                        if isinstance(block, mcp_types.TextContent)
                    )

                    tool_response_parts.append(
                        types.Part.from_function_response(
                            id=fn_call.id,
                            name=fn_name,
                            response={"result": result_text},
                        )
                    )

                contents.append(
                    types.Content(role="user", parts=tool_response_parts)
                )

            final_prompt = (
                f"Based on the completed tool actions ({tools_trace}), generate the final "
                f"structured ResearchReport for goal: {goal}"
            )
            structured_resp = await generate_with_fallback(
                client=client,
                contents=contents + [
                    types.Content(
                        role="user",
                        parts=[types.Part.from_text(text=final_prompt)],
                    )
                ],
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=ResearchReport,
                ),
            )

            if not isinstance(structured_resp.parsed, ResearchReport):
                raise RuntimeError("Model failed to return a valid ResearchReport.")

            report = structured_resp.parsed
            report.tools_executed = tools_trace
            return report
        finally:
            await client.aio.aclose()


if __name__ == "__main__":
    sample_goal = (
        "Analyze the top 3 technical skills remote AI startups look for in junior AI engineers "
        "in 2026, save each finding with high confidence, and create 2 prioritized portfolio action items."
    )
    output = asyncio.run(run_autonomous_agent(sample_goal))
    print(output.model_dump_json(indent=2))