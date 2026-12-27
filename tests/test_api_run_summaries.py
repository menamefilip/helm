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

def test_create_run_summary_requires_valid_run(tmp_path):
    client, _ = make_client(tmp_path)
    response = client.post("/api/runs/9999/summary", json={"summary": "test"})
    assert response.status_code == 404


def test_create_run_summary_persists_and_returns(tmp_path):
    client, _ = make_client(tmp_path)
    helm = _any_project(client)
    chat_id = helm["chats"][0]["id"]
    run = client.post(f"/api/chats/{chat_id}/runs", json={"mode": "work", "prompt": "test run"}).json()

    payload = {
        "summary": "Fixed the context truncation bug. Root cause was off-by-one in _cap_context_sections.",
        "changes": "Fixed _cap_context_sections off-by-one",
        "tests": "Added test_cap_context_sections_edge_case",
        "next_actions": "Review M15a UI after sync",
    }
    created = client.post(f"/api/runs/{run['id']}/summary", json=payload)

    assert created.status_code == 201
    data = created.json()
    assert data["run_id"] == run["id"]
    assert data["summary"] == payload["summary"]
    assert data["changes"] == payload["changes"]
    assert data["tests"] == payload["tests"]
    assert data["next_actions"] == payload["next_actions"]
    assert "id" in data
    assert "created_at" in data


def test_get_run_summary_returns_404_when_missing(tmp_path):
    client, _ = make_client(tmp_path)
    helm = _any_project(client)
    chat_id = helm["chats"][0]["id"]
    run = client.post(f"/api/chats/{chat_id}/runs", json={"mode": "work", "prompt": "find me"}).json()

    response = client.get(f"/api/runs/{run['id']}/summary")
    assert response.status_code == 404


def test_get_run_summary_returns_created_summary(tmp_path):
    client, _ = make_client(tmp_path)
    helm = _any_project(client)
    chat_id = helm["chats"][0]["id"]
    run = client.post(f"/api/chats/{chat_id}/runs", json={"mode": "work", "prompt": "summarize me"}).json()

    payload = {"summary": "Added M15a persistent summaries.", "changes": "New table + API", "tests": "tested", "next_actions": None}
    client.post(f"/api/runs/{run['id']}/summary", json=payload)

    fetched = client.get(f"/api/runs/{run['id']}/summary")
    assert fetched.status_code == 200
    data = fetched.json()
    assert data["summary"] == payload["summary"]
    assert data["changes"] == payload["changes"]
    assert data["next_actions"] == ""


def test_update_run_summary_replaces_existing(tmp_path):
    client, _ = make_client(tmp_path)
    helm = _any_project(client)
    chat_id = helm["chats"][0]["id"]
    run = client.post(f"/api/chats/{chat_id}/runs", json={"mode": "work", "prompt": "update me"}).json()

    client.post(f"/api/runs/{run['id']}/summary", json={"summary": "First version", "changes": "initial", "tests": "", "next_actions": None})
    updated = client.post(f"/api/runs/{run['id']}/summary", json={"summary": "Second version", "changes": "revised", "tests": "", "next_actions": "Ship it"})

    assert updated.status_code == 200  # 200 = update, not 201
    data = updated.json()
    assert data["summary"] == "Second version"
    assert data["next_actions"] == "Ship it"


def test_project_workspace_includes_run_summaries(tmp_path):
    client, _ = make_client(tmp_path)
    helm = _any_project(client)
    chat_id = helm["chats"][0]["id"]
    run = client.post(f"/api/chats/{chat_id}/runs", json={"mode": "work", "prompt": "summary for ws"}).json()
    client.post(f"/api/runs/{run['id']}/summary", json={"summary": "WS test", "changes": "UI", "tests": "browser smoke", "next_actions": None})

    ws = client.get(f"/api/projects/{helm['id']}/workspace").json()
    assert "run_summaries" in ws
    summaries = ws["run_summaries"]
    assert len(summaries) >= 1
    assert summaries[0]["run_id"] == run["id"]
    assert summaries[0]["summary"] == "WS test"


def test_list_project_run_summaries(tmp_path):
    client, _ = make_client(tmp_path)
    helm = _any_project(client)
    chat_id = helm["chats"][0]["id"]
    run_a = client.post(f"/api/chats/{chat_id}/runs", json={"mode": "work", "prompt": "run A"}).json()
    run_b = client.post(f"/api/chats/{chat_id}/runs", json={"mode": "work", "prompt": "run B"}).json()
    client.post(f"/api/runs/{run_a['id']}/summary", json={"summary": "First run", "changes": "", "tests": "", "next_actions": None})
    client.post(f"/api/runs/{run_b['id']}/summary", json={"summary": "Second run", "changes": "", "tests": "", "next_actions": "Deploy"})

    response = client.get(f"/api/projects/{helm['id']}/run-summaries")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 2
    assert data[0]["run_id"] == run_b["id"]  # newest first
    assert data[1]["run_id"] == run_a["id"]


def test_run_summaries_appear_in_context_packet(tmp_path):
    client, _ = make_client(tmp_path)
    helm = _any_project(client)
    chat_id = helm["chats"][0]["id"]
    run = client.post(f"/api/chats/{chat_id}/runs", json={"mode": "work", "prompt": "ctx test"}).json()
    client.post(f"/api/runs/{run['id']}/summary", json={"summary": "Context packet test", "changes": "API", "tests": "pytest", "next_actions": "Verify"})

    packet = client.get(f"/api/chats/{chat_id}/context-packet", params={"include_runs": True}).json()
    packet_text = packet["packet_markdown"]
    assert "Context packet test" in packet_text


# ── M14d Real TEAM spawn bridge tests ────────────────────────────────────


