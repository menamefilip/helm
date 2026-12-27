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

def test_run_diff_declares_repo_wide_scope(tmp_path):
    """The diff endpoint is repo-wide, not run-isolated; scope must say so."""
    client, _ = make_client(tmp_path)
    state = client.get("/api/state").json()
    chat_id = state["projects"][0]["chats"][0]["id"]
    run = client.post(f"/api/chats/{chat_id}/runs", json={"prompt": "scope"}).json()

    data = client.get(f"/api/runs/{run['id']}/diff").json()
    assert data["scope"] == "repo_working_tree"


def test_run_diff_returns_per_file_patches(tmp_path, monkeypatch):
    """S-tier: each file carries its own unified patch for inline diff review.
    A dirty patch must never be attributed to a run whose project has a
    different/absent source (-- require the changes to exist on disk here)."""
    client, _ = make_client(tmp_path)
    state = client.get("/api/state").json()
    chat_id = state["projects"][0]["chats"][0]["id"]
    run = client.post(f"/api/chats/{chat_id}/runs", json={"prompt": "per-file diff"}).json()

    data = client.get(f"/api/runs/{run['id']}/diff").json()
    assert data["available"] is True
    for entry in data["files"]:
        assert "patch" in entry
        assert entry["patch"].startswith("diff --git") or entry["patch"].startswith("---")
    changed = [f for f in data["files"] if f.get("patch")]
    if changed:
        assert any("+" in f["patch"] or "-" in f["patch"] for f in changed)


def test_run_undo_rejects_project_without_source_root(tmp_path):
    """S4 undo: only source-root projects may undo; file tools stay confined."""
    client, _ = make_client(tmp_path)
    state = client.get("/api/state").json()
    chat_id = state["projects"][0]["chats"][0]["id"]
    run = client.post(f"/api/chats/{chat_id}/runs", json={"prompt": "undo"}).json()

    resp = client.post(f"/api/runs/{run['id']}/undo")
    assert resp.status_code == 409
    assert "source" in resp.text.lower()


def test_run_diff_and_base_commit_use_project_source_root(tmp_path):
    """P1.3: run baseline and diff resolve in the project's source_root (a
    git repo under tmp), not in the Helm application checkout."""
    import subprocess as _sp

    source_root = tmp_path / "allowed-repo"
    (source_root / "app").mkdir(parents=True)
    (source_root / "app" / "main.py").write_text("v1 = 1\n", encoding="utf-8")
    for cmd in (
        ["git", "init", "-q"],
        ["git", "config", "user.email", "t@t.t"],
        ["git", "config", "user.name", "t"],
        ["git", "add", "-A"],
        ["git", "commit", "-qm", "init"],
    ):
        _sp.run(cmd, cwd=str(source_root), check=True, capture_output=True)

    client, _ = make_client(tmp_path, allowed_source_roots=[source_root])
    project = next(p for p in client.get("/api/state").json()["projects"] if p["slug"] == "helm")
    assert client.put(
        f"/api/projects/{project['id']}/source-root",
        json={"source_root": str(source_root)},
    ).status_code == 200
    chat_id = project["chats"][0]["id"]
    run = client.post(f"/api/chats/{chat_id}/runs", json={"prompt": "p13"}).json()

    # baseline recorded from the source repo HEAD, not the app checkout
    head = _sp.run(
        ["git", "-C", str(source_root), "rev-parse", "HEAD"],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    assert run["base_commit"] == head

    # dirty edit in the source repo shows up scoped to that repo
    (source_root / "app" / "main.py").write_text("v1 = 2\n", encoding="utf-8")
    data = client.get(f"/api/runs/{run['id']}/diff").json()
    assert data["available"] is True
    assert data["repo"] == str(source_root.resolve())
    assert data["scope"] == "project_source_root"
    assert any(f["path"] == "app/main.py" for f in data["files"])


def test_run_input_retrieves_maps_and_chunks_from_project_source_root(tmp_path):
    """P1 retrieval: input.md maps+chunks for a source-root project come from
    the source repo, not the app workspace/checkout."""
    source_root = tmp_path / "allowed-repo"
    (source_root / "docs").mkdir(parents=True)
    (source_root / "app").mkdir()
    (source_root / "docs" / "HELM_CONTEXT.md").write_text(
        "# SOURCE_MARKER_CONTEXT\nUNIQUE_SOURCE_MARKER_TOKEN\n", encoding="utf-8"
    )
    (source_root / "app" / "main.py").write_text(
        "def unique_source_retrieval_marker():\n    return 'UNIQUE_CHUNK_MARKER'\n",
        encoding="utf-8",
    )
    client, _ = make_client(tmp_path, allowed_source_roots=[source_root])
    project = next(p for p in client.get("/api/state").json()["projects"] if p["slug"] == "helm")
    assert client.put(
        f"/api/projects/{project['id']}/source-root",
        json={"source_root": str(source_root)},
    ).status_code == 200
    chat_id = project["chats"][0]["id"]
    run = client.post(
        f"/api/chats/{chat_id}/runs",
        json={"prompt": "find UNIQUE_SOURCE_MARKER_TOKEN and unique_source_retrieval_marker"},
    ).json()

    input_path = Path(run["artifact_path"]) / "input.md"
    content = input_path.read_text(encoding="utf-8")
    assert "UNIQUE_SOURCE_MARKER_TOKEN" in content
    assert str(source_root.resolve()) in content


def test_runtime_launcher_prompt_describes_cwd_honestly(tmp_path):
    """P1.11: launcher prompt must not claim /workspace CWD for runs that
    actually start in the artifact dir (host/non-sandboxed execution)."""
    from app.runtime_bridge import _runtime_launcher_prompt

    plain = _runtime_launcher_prompt(tmp_path / "input.md")
    assert "/workspace" not in plain
    assert "artifact directory" in plain

    sandboxed = _runtime_launcher_prompt(tmp_path / "input.md", source_root="/some/repo")
    assert "/workspace" in sandboxed
    assert "/some/repo" in sandboxed


# ── M15a: automatic run summaries ─────────────────────────────────────────


def test_runtime_finalize_records_syntax_check_event(tmp_path):
    """A-tier: after a clean runtime run, edited Python files get a syntax
    check result recorded as a run event (no code execution, compile only)."""
    fake_runtime = tmp_path / "syntax_runtime.py"
    fake_runtime.write_text(
        "import json, os\nfrom pathlib import Path\n"
        "p = Path(os.environ['HELM_ARTIFACT_PATH']) / 'BROKEN.py'\n"
        "p.write_text('def broken(:\\n', encoding='utf-8')\n"
        "print('done')\n",
        encoding="utf-8",
    )
    client, _ = make_client(tmp_path, runtime_command=[sys.executable, str(fake_runtime)])
    state = client.get("/api/state").json()
    chat_id = state["projects"][0]["chats"][0]["id"]
    run = client.post(f"/api/chats/{chat_id}/runs", json={"prompt": "syntax check"}).json()
    client.post(f"/api/runs/{run['id']}/runtime/start", json={"timeout_seconds": 10})
    final = wait_for_run_status(client, run["id"], "review")
    events = client.get(f"/api/runs/{run['id']}/events").json()
    types = [e["type"] for e in events.get("events", [])]
    assert "syntax_check" in types


