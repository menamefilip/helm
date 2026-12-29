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

def test_health_returns_ok(tmp_path):
    client, _ = make_client(tmp_path)

    response = client.get("/health")

    assert response.status_code == 200
    payload = response.json()
    # Asserted by subset, not equality: /health also reports which instance
    # answered (`env`, `label`) since the M23 dev/prod split, and an exact-match
    # assertion here would block any future additive field.
    assert payload["status"] == "ok"
    assert payload["service"] == "helm-api"
    assert payload["env"] in {"dev", "live"}
    assert payload["label"]


def test_index_serves_shared_helm_ui(tmp_path):
    client, _ = make_client(tmp_path)

    response = client.get("/")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "Helm" in response.text
    assert 'href="styles.css"' in response.text
    assert 'src="app.js"' in response.text
    assert 'data-resize-agent-console role="separator"' in response.text
    assert 'tabindex="0"' in response.text
    assert 'aria-orientation="vertical"' in response.text


def test_shared_ui_split_css_and_js_are_served(tmp_path):
    client, _ = make_client(tmp_path)

    css = client.get("/styles.css")
    js = client.get("/app.js")

    assert css.status_code == 200
    assert "text/css" in css.headers["content-type"]
    assert "Agent Console" in css.text
    assert js.status_code == 200
    assert "javascript" in js.headers["content-type"]
    assert "renderRunEvents" in js.text



def test_agent_console_has_separate_tools_and_actions_tabs(tmp_path):
    client, _ = make_client(tmp_path)

    html = client.get("/").text
    js = client.get("/app.js").text

    assert 'data-console-activity-tab="tools"' in html
    assert 'data-tools-tab-count' in html
    assert 'data-console-activity-tab="actions"' in html
    assert 'data-actions-tab-count' in html
    assert "function isToolCallEvent" in js
    assert "['tool_call', 'tool_activity'].includes(event?.type)" in js
    assert "function isActionishEvent" in js
    assert "no tool events" in js


def test_shared_ui_assets_are_served(tmp_path):
    client, _ = make_client(tmp_path)

    response = client.get("/assets/helm-logo.png")

    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    assert response.content.startswith(b"\x89PNG")


def test_agent_console_m26_uses_activity_tabs_and_single_progress_panel(tmp_path):
    client, _ = make_client(tmp_path)

    html = client.get("/").text
    js = client.get("/app.js").text
    css = client.get("/styles.css").text

    # Basic console mode removed; Expert toggle also removed — console is
    # permanently Expert and the header no longer shows a mode switch.
    assert 'data-console-mode="basic"' not in html
    assert 'data-console-mode' not in html
    assert 'Expert</button>' not in html
    assert 'data-edit-source-root' in html
    assert 'data-console-activity-tab="thinking"' in html
    assert 'data-console-activity-tab="diff"' in html
    assert 'data-progress-panel' in html
    assert 'data-stage-progress' in html
    assert "function renderProgressPanel" in js
    assert "refreshDiffOutput" in js
    assert "progress-panel" in css
    # M26 intentionally removed the duplicate standalone Expert and TEAM panels.
    assert 'data-console-expert-compact' not in html
    assert 'data-agent-task-bridge' not in html
    assert 'data-team-workflow-panel' not in html


def test_team_workflow_rejects_invalid_role_status_and_cross_project_links(tmp_path):
    client, _ = make_client(tmp_path)
    state = client.get("/api/state").json()
    project_id = state["projects"][0]["id"]
    other_project = client.post("/api/projects", json={"name": "Other Team", "mode_default": "work"}).json()
    other_state = client.get("/api/state").json()
    other_chat_id = next(project for project in other_state["projects"] if project["id"] == other_project["id"])["chats"][0]["id"]

    cross = client.post(
        f"/api/projects/{project_id}/team-workflows",
        json={"title": "Cross project", "chat_id": other_chat_id},
    )
    assert cross.status_code == 400

    workflow = client.post(f"/api/projects/{project_id}/team-workflows", json={"title": "Valid"}).json()
    invalid_role = client.post(f"/api/team-workflows/{workflow['id']}/steps", json={"role": "chaos", "title": "Bad"})
    assert invalid_role.status_code == 422
    invalid_status = client.patch(f"/api/team-workflows/{workflow['id']}/steps/999", json={"status": "maybe"})
    assert invalid_status.status_code == 422


def test_helm_ui_removes_today_workspace_and_agent_status_strip():
    html_path = Path(__file__).resolve().parents[1] / "shared-ui" / "index.html"
    text = html_path.read_text(encoding="utf-8")

    removed_today_selectors = [
        "data-everyday-workspace",
        "data-toggle-everyday-panel",
        "data-quick-capture-input",
        "data-daily-focus-input",
        "data-everyday-today",
        "data-everyday-inbox",
        "Today / Inbox",
    ]
    for selector in removed_today_selectors:
        assert selector not in text

    assert "data-console-subline" in text
    assert "data-status-telegram" not in text
    assert "data-status-memory" not in text
    assert "data-status-team" not in text
    assert "mini-status-strip" not in text
    # M26 intentionally removes the standalone TEAM workflow console panel.
    assert "data-team-workflow-panel" not in text
    assert "data-team-workflow-body" not in text

    app_js = (Path(__file__).resolve().parents[1] / "shared-ui" / "app.js").read_text(encoding="utf-8")
    assert "function renderProgressPanel" in app_js
    assert 'data-console-activity-tab="thinking"' in text


def test_project_delete_confirmation_explains_helm_data_loss_and_keeps_files():
    repo_root = Path(__file__).resolve().parents[1]
    source_app_js = (repo_root / "shared-ui" / "app.js").read_text(encoding="utf-8")
    mirror_path = Path.home() / "ObsidianVault" / "helm" / "ui" / "app.js"
    if mirror_path.exists():
        assert source_app_js == mirror_path.read_text(encoding="utf-8")
    assert "Z Helmu sa odstránia jeho projektové dáta" in source_app_js
    assert "Denné položky a Telegram inbox/outbox záznamy zostanú" in source_app_js
    assert "bez väzby na projekt/chat/správu/run" in source_app_js
    assert "Priečinok a súbory na disku zostanú nedotknuté" in source_app_js


