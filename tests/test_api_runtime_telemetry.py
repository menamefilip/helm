"""DOMAIN tests (split from tests/test_api.py 2026-12-27, behaviour-preserving)."""
import json
import os
from pathlib import Path
import sys
import time

from fastapi.testclient import TestClient

from app.db import connect, init_db
from app.main import create_app, _source_root_sandbox_environment, _runtime_command
from app.workspace import PROJECT_MAP_DOC_PATHS, load_retrieved_context_chunks, render_retrieved_context

from tests.conftest import make_client, wait_for_run_status, _any_project, _make_runtime_state_db

def test_runtime_tool_events_are_harvested_from_agent_state_db(tmp_path, monkeypatch):
    """Tools tab must not show 0: Helm harvests real tool calls from the runtime
    agent's own state DB instead of relying on the agent voluntarily writing events."""
    client, _ = make_client(tmp_path)
    state = client.get("/api/state").json()
    chat_id = state["projects"][0]["chats"][0]["id"]
    run = client.post(f"/api/chats/{chat_id}/runs", json={"prompt": "M16 tool harvest"}).json()

    artifact_path = run["artifact_path"]
    runtime_db = tmp_path / "runtime-state.db"
    _make_runtime_state_db(
        runtime_db,
        artifact_path,
        [
            {"name": "read_file", "args": {"path": "app/main.py"}},
            {"name": "terminal", "args": {"command": "pytest -q"}},
            {"name": "read_file", "args": {"path": "app/db.py"}},
        ],
    )
    monkeypatch.setenv("HELM_RUNTIME_STATE_DB", str(runtime_db))

    events = client.get(f"/api/runs/{run['id']}/events").json()["events"]
    tool_events = [e for e in events if e["type"] == "tool_activity"]

    assert len(tool_events) == 3, f"expected 3 harvested tool events, got {len(tool_events)}"
    payloads = [json.loads(e["payload_json"]) for e in tool_events]
    assert [p["tool"] for p in payloads] == ["read_file", "terminal", "read_file"]
    assert payloads[0]["source"] == "runtime_state_db"
    assert "app/main.py" in str(payloads[0].get("summary") or "")


def test_runtime_tool_event_harvest_is_idempotent(tmp_path, monkeypatch):
    """Repeated polling must not duplicate harvested tool events."""
    client, _ = make_client(tmp_path)
    state = client.get("/api/state").json()
    chat_id = state["projects"][0]["chats"][0]["id"]
    run = client.post(f"/api/chats/{chat_id}/runs", json={"prompt": "M16 idempotent"}).json()

    runtime_db = tmp_path / "runtime-state-2.db"
    _make_runtime_state_db(runtime_db, run["artifact_path"], [{"name": "todo", "args": {}}])
    monkeypatch.setenv("HELM_RUNTIME_STATE_DB", str(runtime_db))

    client.get(f"/api/runs/{run['id']}/events")
    client.get(f"/api/runs/{run['id']}/events")
    events = client.get(f"/api/runs/{run['id']}/events").json()["events"]

    assert len([e for e in events if e["type"] == "tool_activity"]) == 1


def test_runtime_tool_harvest_ignores_unrelated_sessions(tmp_path, monkeypatch):
    """Sessions whose cwd does not match this run's artifact path must be ignored."""
    client, _ = make_client(tmp_path)
    state = client.get("/api/state").json()
    chat_id = state["projects"][0]["chats"][0]["id"]
    run = client.post(f"/api/chats/{chat_id}/runs", json={"prompt": "M16 scoping"}).json()

    runtime_db = tmp_path / "runtime-state-3.db"
    _make_runtime_state_db(runtime_db, "/some/other/run/path", [{"name": "read_file", "args": {}}])
    monkeypatch.setenv("HELM_RUNTIME_STATE_DB", str(runtime_db))

    events = client.get(f"/api/runs/{run['id']}/events").json()["events"]
    assert [e for e in events if e["type"] == "tool_activity"] == []


# ── M16 P0.3/P1: live run progress, diff view, file tree ─────────────────


def test_run_live_progress_streams_partial_stdout_and_tool_counts(tmp_path, monkeypatch):
    """Agent Console must show progress while a run is still executing."""
    client, _ = make_client(tmp_path)
    state = client.get("/api/state").json()
    chat_id = state["projects"][0]["chats"][0]["id"]
    run = client.post(f"/api/chats/{chat_id}/runs", json={"prompt": "M16 live progress"}).json()
    artifact_path = Path(run["artifact_path"])

    (artifact_path / "runtime-stdout.log").write_text("step 1\nstep 2\nstep 3\n", encoding="utf-8")
    runtime_db = tmp_path / "live-state.db"
    _make_runtime_state_db(
        runtime_db,
        str(artifact_path),
        [{"name": "read_file", "args": {"path": "a.py"}}, {"name": "terminal", "args": {"command": "ls"}}],
    )
    monkeypatch.setenv("HELM_RUNTIME_STATE_DB", str(runtime_db))

    resp = client.get(f"/api/runs/{run['id']}/live")
    assert resp.status_code == 200
    data = resp.json()
    assert data["run_id"] == run["id"]
    assert "step 3" in data["stdout_tail"]
    assert data["tool_count"] == 2
    assert data["tools_recent"][0]["tool"] == "read_file"
    assert data["status"] == run["status"]


def test_run_live_progress_returns_404_for_unknown_run(tmp_path):
    client, _ = make_client(tmp_path)
    assert client.get("/api/runs/999999/live").status_code == 404


def test_run_diff_returns_repo_changes_with_stat_and_patch(tmp_path):
    """Diff view: run-scoped git diff so Filip sees what actually changed."""
    client, _ = make_client(tmp_path)
    state = client.get("/api/state").json()
    chat_id = state["projects"][0]["chats"][0]["id"]
    run = client.post(f"/api/chats/{chat_id}/runs", json={"prompt": "M16 diff"}).json()

    resp = client.get(f"/api/runs/{run['id']}/diff")
    assert resp.status_code == 200
    data = resp.json()
    assert data["run_id"] == run["id"]
    assert "repo" in data
    assert "files" in data and isinstance(data["files"], list)
    assert "available" in data


def test_workspace_tree_lists_entries_with_bounded_depth(tmp_path):
    """File tree API must return real entries so MAP tab is not a mockup."""
    client, workspace_root = make_client(tmp_path)
    (workspace_root / "src").mkdir(parents=True, exist_ok=True)
    (workspace_root / "src" / "alpha.py").write_text("print('a')\n", encoding="utf-8")
    (workspace_root / "README.md").write_text("# hi\n", encoding="utf-8")

    resp = client.get("/api/workspace/tree", params={"depth": 2})
    assert resp.status_code == 200
    data = resp.json()
    assert data["root"]
    assert isinstance(data["entries"], list)
    names = {entry["name"] for entry in data["entries"]}
    assert "src" in names or "README.md" in names
    for entry in data["entries"]:
        assert entry["type"] in {"dir", "file"}
        assert "path" in entry


def test_workspace_tree_rejects_path_traversal(tmp_path):
    """Path traversal must not escape the workspace root."""
    client, _ = make_client(tmp_path)
    resp = client.get("/api/workspace/tree", params={"path": "../../etc"})
    assert resp.status_code == 400


def test_runtime_process_tees_stdout_to_log_during_execution(tmp_path):
    """Streaming requires incremental stdout on disk, not buffered-until-exit."""
    from app.main import _execute_runtime_process

    artifact_path = tmp_path / "run-artifacts"
    artifact_path.mkdir()
    run = {"id": 1, "artifact_path": str(artifact_path), "mode": "work", "prompt": "hello"}

    script = "import sys; print('alpha'); print('beta'); sys.stderr.write('warn\\n')"
    result = _execute_runtime_process(run, [sys.executable, "-c", script], timeout_seconds=30)

    assert result["exit_code"] == 0
    assert "alpha" in str(result["stdout"])
    assert "beta" in str(result["stdout"])
    assert "warn" in str(result["stderr"])

    log = artifact_path / "runtime-stdout.log"
    assert log.exists(), "runtime-stdout.log must be written for live streaming"
    body = log.read_text(encoding="utf-8")
    assert "alpha" in body and "beta" in body


def test_runtime_process_survives_large_stderr_without_deadlock(tmp_path):
    """Regression: stderr=PIPE drained only after the stdout loop deadlocks
    once the child fills the ~64KB stderr pipe buffer. AI runtimes are verbose
    on stderr, so this must never hang."""
    from app.main import _execute_runtime_process

    artifact_path = tmp_path / "art-stderr"
    artifact_path.mkdir()
    run = {"id": 1, "artifact_path": str(artifact_path), "mode": "work", "prompt": "x"}

    script = "import sys; sys.stderr.write('x' * 200000); sys.stderr.flush(); print('done')"
    result = _execute_runtime_process(run, [sys.executable, "-c", script], timeout_seconds=30)

    assert result["timed_out"] is False
    assert result["exit_code"] == 0
    assert "done" in str(result["stdout"])
    assert len(str(result["stderr"])) >= 200000


def test_runtime_process_timeout_fires_on_slow_child(tmp_path):
    """Regression: proc.wait(timeout=...) after an unbounded stdout loop meant
    the wall-clock timeout could never fire. A hung runtime must be killed."""
    from app.main import _execute_runtime_process

    artifact_path = tmp_path / "art-timeout"
    artifact_path.mkdir()
    run = {"id": 2, "artifact_path": str(artifact_path), "mode": "work", "prompt": "x"}

    script = "import time, sys; print('start'); sys.stdout.flush(); time.sleep(30)"
    started = time.monotonic()
    result = _execute_runtime_process(run, [sys.executable, "-c", script], timeout_seconds=3)
    elapsed = time.monotonic() - started

    assert result["timed_out"] is True
    assert elapsed < 15, f"timeout did not fire promptly (took {elapsed:.1f}s)"


def test_tool_call_summary_redacts_sensitive_values():
    """Tool arguments can carry secrets; summaries are stored and served."""
    from app.main import _tool_call_summary

    summary = _tool_call_summary("terminal", {"command": "curl -H 'Authorization: Bearer sk-secret123'"})
    assert "sk-secret123" not in summary
    assert "command" in summary

    url_summary = _tool_call_summary("web_fetch", {"url": "https://api.example.com/?token=abc123secret"})
    assert "abc123secret" not in url_summary

    # Non-sensitive keys stay readable for observability
    path_summary = _tool_call_summary("read_file", {"path": "app/main.py"})
    assert "app/main.py" in path_summary


def test_workspace_tree_survives_symlink_cycle(tmp_path):
    """A symlink pointing at an ancestor must not cause runaway traversal."""
    client, workspace_root = make_client(tmp_path)
    nested = workspace_root / "pkg"
    nested.mkdir(parents=True, exist_ok=True)
    (nested / "mod.py").write_text("x = 1\n", encoding="utf-8")
    try:
        (nested / "loop").symlink_to(workspace_root)
    except (OSError, NotImplementedError):
        return  # platform without symlink support

    resp = client.get("/api/workspace/tree", params={"depth": 4})
    assert resp.status_code == 200
    entries = resp.json()["entries"]
    assert len(entries) < 400


def test_workspace_tree_with_project_id_uses_project_root(tmp_path):
    """When project_id is given, tree must return project's root, not default."""
    import sqlite3
    client, workspace_root = make_client(tmp_path)
    state = client.get("/api/state").json()
    project_id = state["projects"][0]["id"]

    # Create a separate project workspace folder
    project_root = tmp_path / "custom-project"
    project_root.mkdir(parents=True, exist_ok=True)
    (project_root / "custom-file.txt").write_text("project data\n", encoding="utf-8")

    # Update project root_path directly in DB (no public PATCH endpoint exists)
    db_path = str(tmp_path / "workspace.db")
    conn = sqlite3.connect(db_path)
    conn.execute("UPDATE projects SET root_path = ? WHERE id = ?", (str(project_root), project_id))
    conn.commit()
    conn.close()

    # Request tree with project_id
    resp = client.get("/api/workspace/tree", params={"project_id": project_id, "depth": 1})
    assert resp.status_code == 200
    data = resp.json()
    assert str(project_root) in data["root"]
    names = {entry["name"] for entry in data["entries"]}
    assert "custom-file.txt" in names


