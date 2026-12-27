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

def test_team_workflow_spawn_status_default_is_none(tmp_path):
    client, _ = make_client(tmp_path)
    helm = _any_project(client)
    chat_id = helm["chats"][0]["id"]
    run = client.post(f"/api/chats/{chat_id}/runs", json={"mode": "work", "prompt": "spawn test"}).json()
    tpl = client.post(f"/api/runs/{run['id']}/team-workflow-template", json={"title": "Spawn"}).json()
    steps = tpl["steps"]
    executor = next(s for s in steps if s["role"] == "executor")
    status = client.get(f"/api/team-workflows/{tpl['id']}/steps/{executor['id']}/spawn").json()
    assert status["spawn_status"] == "none"
    assert status["spawn_command"] == ""
    assert status["spawn_pid"] is None
    assert status["agent_status"] == "queued"


def test_team_workflow_spawn_rejects_non_executor_role(tmp_path):
    client, _ = make_client(tmp_path)
    helm = _any_project(client)
    chat_id = helm["chats"][0]["id"]
    run = client.post(f"/api/chats/{chat_id}/runs", json={"mode": "work", "prompt": "spawn role"}).json()
    tpl = client.post(f"/api/runs/{run['id']}/team-workflow-template", json={"title": "Role"}).json()
    planner = next(s for s in tpl["steps"] if s["role"] == "planner")
    resp = client.post(f"/api/team-workflows/{tpl['id']}/steps/{planner['id']}/spawn")
    assert resp.status_code == 400


def test_team_workflow_spawn_requires_active_run(tmp_path):
    client, _ = make_client(tmp_path)
    helm = _any_project(client)
    workflow = client.post(f"/api/projects/{helm['id']}/team-workflows", json={"title": "No run"}).json()
    resp = client.post(f"/api/team-workflows/{workflow['id']}/steps", json={"role": "executor", "title": "Bad"})
    assert resp.status_code == 201
    step_id = resp.json()["id"]
    spawn = client.post(f"/api/team-workflows/{workflow['id']}/steps/{step_id}/spawn")
    assert spawn.status_code == 400


# ── Token refresh tests ──────────────────────────────────────────────────


