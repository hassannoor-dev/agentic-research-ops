<div align="center">

# Agentic Research & Ops API

**An autonomous multi-step AI research and operations engine built with FastAPI, Model Context Protocol (MCP), SQLite, and the Google GenAI SDK.**

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![MCP Protocol](https://img.shields.io/badge/MCP-JSON--RPC%202.0-111827?style=for-the-badge)](https://modelcontextprotocol.io/)
[![Google GenAI](https://img.shields.io/badge/Google%20GenAI-Gemini%203.5%20%7C%203.8%20%7C%204-4285F4?style=for-the-badge&logo=google&logoColor=white)](https://ai.google.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-Persistent%20State-003B57?style=for-the-badge&logo=sqlite&logoColor=white)](https://www.sqlite.org/)

[**Live Interactive Swagger API (`POST /run-agent`)**](https://agentic-research-ops.onrender.com/docs) · [**Health Check**](https://agentic-research-ops.onrender.com/) · [**Architecture**](#system-architecture)

</div>

---

## Why This Project Exists

Most junior AI repositories stop at single-turn prompt wrappers. **Agentic Research & Ops** implements a decoupled **MCP Host + Autonomous Agent Loop** in pure Python—without heavy wrapper frameworks—so an LLM can inspect persistent memory, reason across multiple tool-calling turns, record structured findings, generate prioritized action items, and output schema-enforced reports over a production REST API.

---

## System Architecture

```mermaid
flowchart LR
    Client["Client / Swagger UI"] -->|POST /run-agent| API["FastAPI Service<br/>(main.py)"]
    API -->|async invoke| Agent["Autonomous Agent Loop<br/>(agent.py)"]
    Agent <-->|GenAI SDK + Fallback Chain| Gemini["Gemini Models<br/>3.5-Flash-Lite / 3.8 / 4"]
    Agent <-->|STDIO JSON-RPC 2.0 Pipes| MCP["MCP Tool Server<br/>(mcp_server.py)"]
    MCP <-->|Parameterized SQL| DB[("SQLite<br/>research_ops.db")]
    API -->|Persist Report JSON| DB
```

### Core Engineering Highlights

- **Autonomous Multi-Step Execution Loop (`agent.py`):** Runs a stateful `async` reasoning loop (`max_steps` configurable) that dynamically discovers MCP tool schemas at runtime, translates them into Google GenAI `FunctionDeclaration` objects, executes requested tools, appends tool outputs back into conversation context, and terminates automatically once the objective is fulfilled.
- **Decoupled MCP Subprocess over STDIO (`mcp_server.py`):** Launches the MCP tool server as an isolated child process (`StdioServerParameters`) over standard input/output streams, keeping tool execution cleanly separated from the HTTP layer.
- **Production Resilience & Model Failover:** Implements `generate_with_fallback()` with exponential backoff and automatic failover across `gemini-3.5-flash-lite`, `gemini-3.8-flash`, and `gemini-4-hydrogen` to survive transient `429` rate limits and `503` demand spikes.
- **Strict Pydantic Output Enforcement:** Compiles every completed agent trace into a validated `ResearchReport` schema (`goal`, `executive_summary`, `key_findings`, `action_items`, and `tools_executed`).
- **Durable SQLite Persistence (`main.py`):** Stores findings, prioritized action items, and historical JSON reports in `research_ops.db` with `ExceptionGroup` unpacking for transparent API error diagnostics.

---

## Live Execution Trace Example

Sending a single high-level objective to `POST /run-agent` triggers the agent to autonomously inspect prior state, save structured findings, and generate follow-up tasks:

<details>
<summary><b>Click to inspect a real <code>200 OK</code> autonomous agent run & tool trace</b></summary>

#### Request (`POST /run-agent`)
```json
{
  "goal": "Analyze the top 3 technical skills remote AI startups look for in junior AI engineers in 2026, save each finding with high confidence, and create 2 prioritized portfolio action items.",
  "max_steps": 8
}
```

#### Response (`ResearchReport`)
```json
{
  "goal": "Analyze the top 3 technical skills remote AI startups look for in junior AI engineers in 2026, save each finding with high confidence, and create 2 prioritized portfolio action items.",
  "executive_summary": "Analysis of remote AI startup hiring trends for junior AI engineers in 2026 reveals a clear shift towards applied systems engineering over pure machine learning theory. The top three high-confidence skills are Agentic Workflow Architecture, Advanced RAG Pipeline Optimization, and LLMOps/Production Reliability.",
  "key_findings": [
    "Skill 1: Agentic Workflow Architecture & Tool Use (LLM orchestrations, function calling, reliable multi-agent coordination).",
    "Skill 2: RAG Pipeline Optimization & Vector DB Integration (Hybrid search, semantic chunking, evaluation frameworks like RAGAS).",
    "Skill 3: LLMOps & Production Reliability (Latency profiling, cost optimization, guardrails, and monitoring)."
  ],
  "action_items": [
    "Build a multi-agent orchestration project featuring structured tool use and self-correction loops to showcase agentic workflow architecture.",
    "Deploy a production-grade RAG pipeline featuring hybrid search (BM25 + vector) and automated evaluation metrics."
  ],
  "tools_executed": [
    "get_all_findings({})",
    "save_finding({\"confidence\": \"high\", \"summary\": \"Skill 1: Agentic Workflow Architecture & Tool Use...\", \"topic\": \"Junior AI Engineer Skill 1 - 2026\"})",
    "save_finding({\"confidence\": \"high\", \"summary\": \"Skill 2: RAG Pipeline Optimization & Vector DB Integration...\", \"topic\": \"Junior AI Engineer Skill 2 - 2026\"})",
    "save_finding({\"confidence\": \"high\", \"summary\": \"Skill 3: LLMOps & Production Reliability...\", \"topic\": \"Junior AI Engineer Skill 3 - 2026\"})",
    "create_action_item({\"priority\": \"high\", \"task\": \"Build a multi-agent orchestration project...\"})",
    "create_action_item({\"priority\": \"high\", \"task\": \"Deploy a production-grade RAG pipeline...\"})"
  ]
}
```
</details>

---

## Exposed MCP Tools & API Endpoints

### MCP Server Tools (`mcp_server.py`)
| Tool | Parameters | Description |
| :--- | :--- | :--- |
| `save_finding` | `topic`, `summary`, `confidence` (`low`/`medium`/`high`) | Persists a verified research insight into SQLite |
| `get_all_findings` | *(none)* | Queries previously stored findings so the agent avoids duplicate work |
| `create_action_item` | `task`, `priority` (`low`/`medium`/`high`) | Records prioritized operational follow-up tasks in SQLite |

### FastAPI REST Endpoints (`main.py`)
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/` | Health check confirming service status |
| `POST` | `/run-agent` | Runs the autonomous MCP agent loop and stores the resulting `ResearchReport` |
| `GET` | `/reports` | Retrieves all historical `ResearchReport` records from newest to oldest |

---

## Project Structure

```text
agentic-research-ops/
├── mcp_server.py       # Standalone MCP server exposing SQLite research & task tools
├── agent.py            # Async MCP client, schema translator, fallback wrapper & Gemini agent loop
├── main.py             # FastAPI application, CORS configuration, and report persistence
├── requirements.txt    # Pinned production dependencies
└── README.md
```

---

## Quickstart (Local Development)

1. **Clone the repository**
   ```bash
   git clone https://github.com/hassannoor-dev/agentic-research-ops.git
   cd agentic-research-ops
   ```

2. **Create and activate a virtual environment**
   ```bash
   python -m venv venv
   venv\Scripts\activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure your Gemini API key**
   Create a `.env` file in the root directory:
   ```env
   GEMINI_API_KEY=your_api_key_here
   ```

5. **Run the FastAPI server**
   ```bash
   fastapi dev main.py
   ```
   Open `[http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)` to test `POST /run-agent` interactively.