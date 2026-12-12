import json
import sqlite3
import traceback
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from agent import ResearchReport, run_autonomous_agent

DB_PATH = Path(__file__).parent / "research_ops.db"

app = FastAPI(
    title="Agentic Research & Ops API",
    description="Autonomous Gemini agent orchestrating persistent SQLite tools over Model Context Protocol (MCP).",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class AgentGoalRequest(BaseModel):
    goal: str = Field(
        min_length=5,
        max_length=1000,
        description="High-level research or operational objective for the autonomous MCP agent",
    )
    max_steps: int = Field(default=8, ge=1, le=12)


def init_reports_table() -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                goal TEXT NOT NULL,
                report_json TEXT NOT NULL
            )
            """
        )


init_reports_table()


@app.get("/")
def health_check() -> dict[str, str]:
    return {"status": "online", "service": "agentic-research-ops"}


@app.post("/run-agent", response_model=ResearchReport)
async def execute_agent(payload: AgentGoalRequest) -> ResearchReport:
    try:
        report = await run_autonomous_agent(
            goal=payload.goal.strip(),
            max_steps=payload.max_steps,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except BaseExceptionGroup as eg:
        details = "".join(traceback.format_exception(eg))
        raise HTTPException(status_code=502, detail=details[-600:]) from eg
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Agent execution failed: {exc}") from exc

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "INSERT INTO reports (goal, report_json) VALUES (?, ?)",
            (report.goal, report.model_dump_json()),
        )

    return report


@app.get("/reports")
def list_reports() -> list[dict]:
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT id, goal, report_json FROM reports ORDER BY id DESC"
        ).fetchall()

    return [
        {
            "id": row["id"],
            "goal": row["goal"],
            "report": json.loads(row["report_json"]),
        }
        for row in rows
    ]