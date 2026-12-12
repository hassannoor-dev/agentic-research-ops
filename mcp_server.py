import sqlite3
from pathlib import Path
from typing import Literal
from mcp.server import MCPServer

DB_PATH = Path(__file__).parent / "research_ops.db"

mcp = MCPServer("ResearchOpsTools")


def init_db() -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS findings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                topic TEXT NOT NULL,
                summary TEXT NOT NULL,
                confidence TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS action_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task TEXT NOT NULL,
                priority TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'open'
            )
            """
        )


init_db()


@mcp.tool()
def save_finding(
    topic: str,
    summary: str,
    confidence: Literal["low", "medium", "high"] = "high",
) -> dict[str, str | int]:
    """Save a verified research finding into the persistent SQLite knowledge store."""
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.execute(
            "INSERT INTO findings (topic, summary, confidence) VALUES (?, ?, ?)",
            (topic.strip(), summary.strip(), confidence),
        )
    return {
        "finding_id": int(cursor.lastrowid or 0),
        "topic": topic.strip(),
        "confidence": confidence,
    }


@mcp.tool()
def get_all_findings() -> list[dict[str, str | int]]:
    """Retrieve all previously saved research findings from SQLite."""
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT id, topic, summary, confidence FROM findings ORDER BY id DESC"
        ).fetchall()
    return [dict(row) for row in rows]


@mcp.tool()
def create_action_item(
    task: str,
    priority: Literal["low", "medium", "high"] = "medium",
) -> dict[str, str | int]:
    """Create a prioritized follow-up action item based on research findings."""
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.execute(
            "INSERT INTO action_items (task, priority) VALUES (?, ?)",
            (task.strip(), priority),
        )
    return {
        "action_id": int(cursor.lastrowid or 0),
        "task": task.strip(),
        "priority": priority,
    }


if __name__ == "__main__":
    mcp.run()