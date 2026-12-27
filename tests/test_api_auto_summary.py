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

def test_summary_generated_automatically_on_runtime_success(tmp_path):
    """A completed runtime run must produce a project_run_summaries row without any HTTP POST."""
    client, workspace_root = make_client(tmp_path)
    helm = _any_project(client)
    chat_id = helm["chats"][0]["id"]
    run = client.post(f"/api/chats/{chat_id}/runs", json={"mode": "work", "prompt": "add feature X"}).json()

    import sys
    from app.main import _execute_runtime_process, _finalize_runtime_bridge
    from app.db import connect

    script = "import sys; print('Implemented feature X'); print('3 passed'); sys.exit(0)"
    with connect(tmp_path / "workspace.db") as conn:
        row = conn.execute("SELECT * FROM runs WHERE id = ?", (run["id"],)).fetchone()
        run_row = dict(row)
        result = _execute_runtime_process(run_row, [sys.executable, "-c", script], timeout_seconds=30)
        _finalize_runtime_bridge(conn, run_row, result)

    response = client.get(f"/api/runs/{run['id']}/summary")
    assert response.status_code == 200, "auto-summary should exist after successful runtime"
    data = response.json()
    assert data["summary"], "summary text must not be empty"
    assert data["run_id"] == run["id"]


def test_auto_summary_is_idempotent_and_does_not_clobber_manual(tmp_path):
    """Manual summary must win over a later auto-generated one."""
    client, workspace_root = make_client(tmp_path)
    helm = _any_project(client)
    chat_id = helm["chats"][0]["id"]
    run = client.post(f"/api/chats/{chat_id}/runs", json={"mode": "work", "prompt": "manual first"}).json()
    client.post(f"/api/runs/{run['id']}/summary", json={"summary": "HUMAN WROTE THIS", "changes": "", "tests": "", "next_actions": None})

    import sys
    from app.main import _execute_runtime_process, _finalize_runtime_bridge
    from app.db import connect

    with connect(tmp_path / "workspace.db") as conn:
        run_row = dict(conn.execute("SELECT * FROM runs WHERE id = ?", (run["id"],)).fetchone())
        result = _execute_runtime_process(run_row, [sys.executable, "-c", "print('auto text')"], timeout_seconds=30)
        _finalize_runtime_bridge(conn, run_row, result)

    data = client.get(f"/api/runs/{run['id']}/summary").json()
    assert data["summary"] == "HUMAN WROTE THIS", "auto-summary must not overwrite a human-authored summary"


def test_no_auto_summary_on_failed_run(tmp_path):
    """Failed runs should not produce a misleading success summary."""
    client, workspace_root = make_client(tmp_path)
    helm = _any_project(client)
    chat_id = helm["chats"][0]["id"]
    run = client.post(f"/api/chats/{chat_id}/runs", json={"mode": "work", "prompt": "will fail"}).json()

    import sys
    from app.main import _execute_runtime_process, _finalize_runtime_bridge
    from app.db import connect

    with connect(tmp_path / "workspace.db") as conn:
        run_row = dict(conn.execute("SELECT * FROM runs WHERE id = ?", (run["id"],)).fetchone())
        result = _execute_runtime_process(run_row, [sys.executable, "-c", "import sys; sys.exit(1)"], timeout_seconds=30)
        _finalize_runtime_bridge(conn, run_row, result)

    assert client.get(f"/api/runs/{run['id']}/summary").status_code == 404


def test_no_auto_summary_when_runtime_never_started(tmp_path):
    """A run that never dispatched must not get a summary.

    M20 regression: the M19 backfill produced a summary for live run 19, whose
    runtime never started. Its `output.md` was still the untouched template, so
    the stored summary literally read "_TODO: vystup stage._" and would have been
    re-injected into later prompts as if it were a real result.
    """
    client, _ = make_client(tmp_path)
    helm = _any_project(client)
    chat_id = helm["chats"][0]["id"]
    run = client.post(f"/api/chats/{chat_id}/runs", json={"mode": "work", "prompt": "co je helm?"}).json()

    from app.main import _auto_run_summary
    from app.db import connect

    with connect(tmp_path / "workspace.db") as conn:
        run_row = dict(conn.execute("SELECT * FROM runs WHERE id = ?", (run["id"],)).fetchone())
        # No runtime_started event exists for this run.
        _auto_run_summary(conn, run_row, {"stdout": "", "stderr": "", "exit_code": 0, "timed_out": False})

    assert client.get(f"/api/runs/{run['id']}/summary").status_code == 404, (
        "a run whose runtime never started must not get an auto summary"
    )


def test_auto_summary_changes_omits_files_without_a_run_baseline(tmp_path):
    """`changes` must describe the run, not the developer's working tree.

    M20 regression: `_repo_diff_payload` ignores run_id and shells out to
    `git diff HEAD` against the real repo (it resolves via `__file__`, so
    tmp_path does not isolate it). Every backfilled summary therefore claimed the
    same two files (app/main.py, tests/test_api.py) -- files that were merely
    dirty in the repo at backfill time.

    Deterministic form: a run with no recorded baseline cannot know what it
    changed, so it must report no file list at all. Fabricated provenance is
    worse than an empty field.
    """
    client, _ = make_client(tmp_path)
    helm = _any_project(client)
    chat_id = helm["chats"][0]["id"]
    run = client.post(f"/api/chats/{chat_id}/runs", json={"mode": "work", "prompt": "quick question"}).json()

    import sys
    from app.main import _execute_runtime_process, _finalize_runtime_bridge
    from app.db import connect

    with connect(tmp_path / "workspace.db") as conn:
        # Simulate a legacy/pre-M20 run: no baseline was captured.
        conn.execute("UPDATE runs SET base_commit = NULL WHERE id = ?", (run["id"],))
        conn.commit()
        run_row = dict(conn.execute("SELECT * FROM runs WHERE id = ?", (run["id"],)).fetchone())
        result = _execute_runtime_process(
            run_row, [sys.executable, "-c", "print('done, no files touched')"], timeout_seconds=30
        )
        _finalize_runtime_bridge(conn, run_row, result)

    resp = client.get(f"/api/runs/{run['id']}/summary")
    assert resp.status_code == 200
    changes = resp.json()["changes"]
    assert "file(s)" not in changes, (
        f"run without a baseline must not claim a file list, got {changes!r}"
    )
    assert "app/main.py" not in changes, (
        f"summary attributed unrelated repo files to this run: {changes!r}"
    )


def test_auto_summary_extracts_test_results(tmp_path):
    """Test counts in runtime stdout should land in the tests column."""
    client, workspace_root = make_client(tmp_path)
    helm = _any_project(client)
    chat_id = helm["chats"][0]["id"]
    run = client.post(f"/api/chats/{chat_id}/runs", json={"mode": "work", "prompt": "run tests"}).json()

    import sys
    from app.main import _execute_runtime_process, _finalize_runtime_bridge
    from app.db import connect

    with connect(tmp_path / "workspace.db") as conn:
        run_row = dict(conn.execute("SELECT * FROM runs WHERE id = ?", (run["id"],)).fetchone())
        result = _execute_runtime_process(run_row, [sys.executable, "-c", "print('127 passed in 4.40s')"], timeout_seconds=30)
        _finalize_runtime_bridge(conn, run_row, result)

    data = client.get(f"/api/runs/{run['id']}/summary").json()
    assert "127 passed" in data["tests"], f"expected test counts harvested, got {data['tests']!r}"

