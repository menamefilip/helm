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

def test_project_workspace_returns_context_sections_and_project_run_history(tmp_path):
    client, _ = make_client(tmp_path)
    state = client.get("/api/state", params={"mode": "sideproject"}).json()
    helm = next(project for project in state["projects"] if project["slug"] == "helm")
    chat_id = helm["chats"][0]["id"]
    run = client.post(f"/api/chats/{chat_id}/runs", json={"mode": "work", "prompt": "M9 history"}).json()

    response = client.get(f"/api/projects/{helm['id']}/workspace")

    assert response.status_code == 200
    data = response.json()
    assert data["project"]["id"] == helm["id"]
    assert set(data) >= {"project", "context", "goals", "tasks", "files", "notes", "stage_defaults", "run_history"}
    assert "CONTEXT.md" in data["context"]["path"]
    assert [row["id"] for row in data["run_history"]] == [run["id"]]


def test_can_update_project_context_file(tmp_path):
    client, workspace_root = make_client(tmp_path)
    project = client.post("/api/projects", json={"name": "Context Project", "mode_default": "work"}).json()
    content = "# Context Project\n\nCurrent focus: M9 workspace."

    updated = client.put(f"/api/projects/{project['id']}/context", json={"content": content})

    assert updated.status_code == 200
    data = updated.json()
    assert data["content"] == content
    expected = workspace_root / "domains" / "ai-it" / "active" / "context-project" / "CONTEXT.md"
    assert data["path"] == str(expected)
    assert expected.read_text(encoding="utf-8") == content


def test_project_goals_tasks_notes_files_and_stage_defaults_are_scoped(tmp_path):
    client, _ = make_client(tmp_path)
    alpha = client.post("/api/projects", json={"name": "Alpha", "mode_default": "work"}).json()
    beta = client.post("/api/projects", json={"name": "Beta", "mode_default": "work"}).json()

    goal = client.post(f"/api/projects/{alpha['id']}/goals", json={"title": "Ship M9"})
    task = client.post(f"/api/projects/{alpha['id']}/tasks", json={"title": "Write tests", "priority": 1})
    note = client.post(f"/api/projects/{alpha['id']}/notes", json={"title": "Decision", "content": "Keep M9 small"})
    file_row = client.post(f"/api/projects/{alpha['id']}/files", json={"path": "CONTEXT.md", "label": "Project context"})
    default = client.put(
        f"/api/projects/{alpha['id']}/stage-defaults/plan",
        json={"instructions": "Inspect project context first", "artifact_template": "# Plan\n"},
    )
    completed = client.patch(f"/api/projects/{alpha['id']}/tasks/{task.json()['id']}", json={"status": "done"})

    assert goal.status_code == task.status_code == note.status_code == file_row.status_code == 201
    assert default.status_code == 200
    assert completed.status_code == 200
    assert completed.json()["status"] == "done"

    alpha_workspace = client.get(f"/api/projects/{alpha['id']}/workspace").json()
    beta_workspace = client.get(f"/api/projects/{beta['id']}/workspace").json()
    assert [row["title"] for row in alpha_workspace["goals"]] == ["Ship M9"]
    assert [row["status"] for row in alpha_workspace["tasks"]] == ["done"]
    assert [row["title"] for row in alpha_workspace["notes"]] == ["Decision"]
    assert [row["path"] for row in alpha_workspace["files"]] == ["CONTEXT.md"]
    assert next(row for row in alpha_workspace["stage_defaults"] if row["stage"] == "plan")["instructions"] == "Inspect project context first"
    assert beta_workspace["goals"] == []
    assert beta_workspace["tasks"] == []
    assert beta_workspace["notes"] == []
    assert beta_workspace["files"] == []


def test_project_file_path_traversal_is_blocked(tmp_path):
    client, _ = make_client(tmp_path)
    project = client.post("/api/projects", json={"name": "Safe Files", "mode_default": "work"}).json()

    response = client.post(f"/api/projects/{project['id']}/files", json={"path": "../secret.txt", "label": "bad"})

    assert response.status_code == 400


def test_run_creation_uses_chat_project_mode_and_includes_project_context(tmp_path):
    client, workspace_root = make_client(tmp_path)
    project = client.post("/api/projects", json={"name": "School Context", "mode_default": "learning"}).json()
    context_path = workspace_root / "domains" / "school" / "active" / "school-context" / "CONTEXT.md"
    context_path.write_text("# School Context\n\nSCHOOL_ONLY_CONTEXT", encoding="utf-8")
    state = client.get("/api/state", params={"mode": "learning"}).json()
    chat_id = next(row for row in state["projects"] if row["id"] == project["id"])["chats"][0]["id"]

    run = client.post(f"/api/chats/{chat_id}/runs", json={"mode": "work", "prompt": "use context"})

    assert run.status_code == 201
    data = run.json()
    assert data["mode"] == "learning"
    input_md = client.get(f"/api/runs/{data['id']}/artifacts/input.md").json()["content"]
    assert "SCHOOL_ONLY_CONTEXT" in input_md

def test_seeded_project_workspace_context_paths_are_under_workspace_root(tmp_path):
    client, workspace_root = make_client(tmp_path)
    projects = client.get("/api/state").json()["projects"]

    for project in projects:
        root = Path(project["root_path"])
        assert root == workspace_root or workspace_root in root.parents
        workspace = client.get(f"/api/projects/{project['id']}/workspace").json()
        context_path = Path(workspace["context"]["path"])
        assert context_path == root / "CONTEXT.md"
        assert context_path == workspace_root or workspace_root in context_path.parents



