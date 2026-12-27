import json
import os
from pathlib import Path
import sys
import time

from fastapi.testclient import TestClient

from app.db import connect, init_db
from app.main import create_app, _source_root_sandbox_environment, _runtime_command
from app.workspace import PROJECT_MAP_DOC_PATHS, load_retrieved_context_chunks, render_retrieved_context


def make_client(tmp_path, **app_kwargs):
    workspace_root = tmp_path / "helm"
    app = create_app(db_path=tmp_path / "workspace.db", workspace_root=workspace_root, **app_kwargs)
    return TestClient(app), workspace_root


def wait_for_run_status(client, run_id: int, expected: str, timeout: float = 5.0):
    """Wait for a run status.

    Since M18 a clean run no longer parks in `review` — it auto-advances to
    completed/final_output. Tests that wait for `review` therefore accept any
    terminal success state, so they assert "the runtime finished OK" rather than
    pinning an intermediate stage.
    """
    terminal_success = {"review", "approved", "completed"}
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        response = client.get(f"/api/runs/{run_id}/stages")
        assert response.status_code == 200
        last = response.json()["run"]
        if last["status"] == expected:
            return last
        if expected == "review" and last["status"] in terminal_success:
            return last
        time.sleep(0.05)
    raise AssertionError(f"Run {run_id} did not reach {expected}; last={last}")



def _any_project(client):
    """Return any project from the state (creates one if none exist)."""
    state = client.get("/api/state", params={"mode": "sideproject"}).json()
    if state["projects"]:
        return state["projects"][0]
    created = client.post("/api/projects", json={"name": "Helper Project", "mode_default": "work"}).json()
    state = client.get("/api/state", params={"mode": "work"}).json()
    return next(p for p in state["projects"] if p["id"] == created["id"])


# ── M16 P0.2: runtime tool-event harvest from agent state DB ──────────────


def _make_runtime_state_db(path: Path, artifact_path: str, tool_calls: list[dict]) -> None:
    """Build a minimal Hermes-profile-shaped state.db with tool calls.

    NOTE: this fixture writes the assistant `tool_calls` JSON shape only. Real
    Hermes also records executed tools as role='tool' rows with tool_calls NULL;
    see tests/test_tool_harvest_fix.py for that shape (it is the common case and
    was silently dropped until M19).
    """
    import sqlite3

    conn = sqlite3.connect(path)
    conn.execute(
        "CREATE TABLE sessions (id TEXT PRIMARY KEY, source TEXT, system_prompt TEXT, started_at REAL)"
    )
    conn.execute(
        "CREATE TABLE messages (id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT, role TEXT, "
        "content TEXT, tool_calls TEXT, tool_name TEXT, timestamp REAL)"
    )
    conn.execute(
        "INSERT INTO sessions(id, source, system_prompt, started_at) VALUES (?,?,?,?)",
        ("sess-1", "cli", f"Current working directory: {artifact_path}\n", 1000.0),
    )
    for index, call in enumerate(tool_calls):
        conn.execute(
            "INSERT INTO messages(session_id, role, content, tool_calls, tool_name, timestamp) "
            "VALUES (?,?,?,?,?,?)",
            (
                "sess-1",
                "assistant",
                "",
                json.dumps([{"function": {"name": call["name"], "arguments": json.dumps(call.get("args", {}))}}]),
                None,
                1000.0 + index,
            ),
        )
    conn.commit()
    conn.close()
