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

def test_run_creation_initializes_stage_workflow(tmp_path):
    client, _ = make_client(tmp_path)
    chat_id = client.get("/api/state").json()["projects"][0]["chats"][0]["id"]

    run = client.post(f"/api/chats/{chat_id}/runs", json={"mode": "work", "prompt": "stage flow"}).json()

    assert run["current_stage"] == "input"
    assert run["stage_status"] == "active"
    stages = client.get(f"/api/runs/{run['id']}/stages")
    assert stages.status_code == 200
    stage_rows = stages.json()["stages"]
    assert [stage["name"] for stage in stage_rows] == ["input", "plan", "execute", "review", "final_output"]
    assert [stage["status"] for stage in stage_rows] == ["active", "pending", "pending", "pending", "pending"]


def test_advance_stage_moves_forward_and_records_events(tmp_path):
    client, _ = make_client(tmp_path)
    chat_id = client.get("/api/state").json()["projects"][0]["chats"][0]["id"]
    run = client.post(f"/api/chats/{chat_id}/runs", json={"mode": "work", "prompt": "advance me"}).json()

    advanced = client.post(f"/api/runs/{run['id']}/advance-stage", json={"note": "input captured"})

    assert advanced.status_code == 200
    data = advanced.json()
    assert data["run"]["current_stage"] == "plan"
    assert data["run"]["status"] == "running"
    assert [stage["status"] for stage in data["stages"]] == ["completed", "active", "pending", "pending", "pending"]

    events = client.get(f"/api/runs/{run['id']}/events").json()["events"]
    event_types = [event["type"] for event in events]
    assert "stage_advanced" in event_types
    assert event_types[-1] == "stage_started"
    payloads = [json.loads(event["payload_json"]) for event in events if event["type"] == "stage_advanced"]
    assert payloads[-1]["from"] == "input"
    assert payloads[-1]["to"] == "plan"

    audit_log = client.get(f"/api/runs/{run['id']}/artifacts/events.jsonl").json()["content"]
    assert "stage_advanced" in audit_log
    assert "stage_started" in audit_log


def test_advance_stage_can_finalize_run(tmp_path):
    client, _ = make_client(tmp_path)
    chat_id = client.get("/api/state").json()["projects"][0]["chats"][0]["id"]
    run = client.post(f"/api/chats/{chat_id}/runs", json={"mode": "work", "prompt": "finish me"}).json()

    for _ in range(5):
        response = client.post(f"/api/runs/{run['id']}/advance-stage", json={})
        assert response.status_code == 200

    data = response.json()
    assert data["run"]["current_stage"] == "final_output"
    assert data["run"]["status"] == "completed"
    assert [stage["status"] for stage in data["stages"]] == ["completed", "completed", "completed", "completed", "completed"]


def test_rerun_stage_resets_current_stage(tmp_path):
    client, _ = make_client(tmp_path)
    chat_id = client.get("/api/state").json()["projects"][0]["chats"][0]["id"]
    run = client.post(f"/api/chats/{chat_id}/runs", json={"mode": "work", "prompt": "rerun flow"}).json()
    client.post(f"/api/runs/{run['id']}/advance-stage", json={})
    client.post(f"/api/runs/{run['id']}/advance-stage", json={})

    rerun = client.post(f"/api/runs/{run['id']}/rerun-stage", json={"stage": "plan", "reason": "scope changed"})

    assert rerun.status_code == 200
    assert rerun.json()["current_stage"] == "plan"
    assert rerun.json()["stage_status"] == "active"
    assert rerun.json()["status"] == "queued"
    stages = client.get(f"/api/runs/{run['id']}/stages").json()["stages"]
    assert [stage["status"] for stage in stages] == ["completed", "active", "pending", "pending", "pending"]


def test_approve_review_stage_moves_to_final_output(tmp_path):
    client, _ = make_client(tmp_path)
    chat_id = client.get("/api/state").json()["projects"][0]["chats"][0]["id"]
    run = client.post(f"/api/chats/{chat_id}/runs", json={"mode": "work", "prompt": "review gate"}).json()
    for _ in range(3):
        client.post(f"/api/runs/{run['id']}/advance-stage", json={})

    at_review = client.get(f"/api/runs/{run['id']}/stages").json()["run"]
    assert at_review["current_stage"] == "review"

    approved = client.post(f"/api/runs/{run['id']}/approve", json={"note": "ship it"})

    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"
    assert approved.json()["current_stage"] == "final_output"


def test_runtime_start_without_confirmation_runs_immediately(tmp_path):
    fake_runtime = tmp_path / "direct_runtime.py"
    fake_runtime.write_text("print('Direct runtime odpoveď.')\n", encoding="utf-8")
    client, _ = make_client(tmp_path, runtime_command=[sys.executable, str(fake_runtime)])
    chat_id = client.get("/api/state").json()["projects"][0]["chats"][0]["id"]
    run = client.post(f"/api/chats/{chat_id}/runs", json={"mode": "work", "prompt": "direct runtime"}).json()

    response = client.post(f"/api/runs/{run['id']}/runtime/start", json={"timeout_seconds": 10})

    assert response.status_code == 202
    data = response.json()
    assert "approval" not in data
    assert "requires_approval" not in data
    assert data["run"]["status"] == "running"
    assert data["runtime"]["background"] is True
    wait_for_run_status(client, run["id"], "review")
    messages = client.get(f"/api/chats/{chat_id}/messages").json()["messages"]
    assert messages[-1]["content"] == "Direct runtime odpoveď."
    events = client.get(f"/api/runs/{run['id']}/events").json()["events"]
    event_types = [event["type"] for event in events]
    assert "runtime_started" in event_types
    assert "runtime_completed" in event_types
    assert "approval_requested" not in event_types
    assert "approval_approved" not in event_types
    assert "approval_denied" not in event_types


def test_runtime_start_accepts_long_helm_timeout_for_complex_tasks(tmp_path):
    fake_runtime = tmp_path / "sleepy_runtime.py"
    fake_runtime.write_text("print('timeout accepted')\n", encoding="utf-8")
    client, _ = make_client(tmp_path, runtime_command=[sys.executable, str(fake_runtime)])
    project = client.get("/api/state?mode=sideproject").json()["projects"][0]
    chat_id = project["chats"][0]["id"]
    run = client.post(f"/api/chats/{chat_id}/runs", json={"mode": "sideproject", "prompt": "complex ui redesign"}).json()

    response = client.post(
        f"/api/runs/{run['id']}/runtime/start",
        json={"timeout_seconds": 900, "confirmed_external_runtime": False},
    )

    assert response.status_code == 202
    assert response.json()["runtime"]["background"] is True


def test_approval_endpoints_are_removed(tmp_path):
    client, _ = make_client(tmp_path, runtime_command=[sys.executable, "-c", "print('ok')"])
    chat_id = client.get("/api/state").json()["projects"][0]["chats"][0]["id"]
    run = client.post(f"/api/chats/{chat_id}/runs", json={"mode": "work", "prompt": "no approvals"}).json()

    assert client.get("/api/approvals").status_code == 404
    assert client.get(f"/api/runs/{run['id']}/approvals").status_code == 404
    assert client.post(f"/api/runs/{run['id']}/approvals/1/approve", json={"note": "x"}).status_code == 404
    assert client.post(f"/api/runs/{run['id']}/approvals/1/deny", json={"note": "x"}).status_code == 404


def test_chat_run_loop_persists_user_message_starts_runtime_and_saves_reply(tmp_path):
    fake_runtime = tmp_path / "chat_run_runtime.py"
    fake_runtime.write_text("import os\nprint('Bob odpovedá na: ' + os.environ['HELM_RUN_PROMPT'])\n", encoding="utf-8")
    client, _ = make_client(tmp_path, runtime_command=[sys.executable, str(fake_runtime)])
    chat_id = client.get("/api/state").json()["projects"][0]["chats"][0]["id"]

    response = client.post(
        f"/api/chats/{chat_id}/run-loop",
        json={"content": "Sprav krátky smoke test", "start_runtime": True, "timeout_seconds": 10},
    )

    assert response.status_code == 201
    data = response.json()
    assert "approval" not in data
    assert "requires_approval" not in data
    assert data["message"]["role"] == "user"
    assert data["message"]["content"] == "Sprav krátky smoke test"
    assert data["run"]["prompt"] == "Sprav krátky smoke test"
    assert data["run"]["status"] == "running"
    assert data["runtime"]["background"] is True
    wait_for_run_status(client, data["run"]["id"], "review")
    messages = client.get(f"/api/chats/{chat_id}/messages").json()["messages"]
    assert [(message["role"], message["content"]) for message in messages] == [
        ("user", "Sprav krátky smoke test"),
        ("assistant", "Bob odpovedá na: Sprav krátky smoke test"),
    ]
    events = client.get(f"/api/runs/{data['run']['id']}/events").json()["events"]
    event_types = [event["type"] for event in events]
    assert "runtime_started" in event_types
    assert "runtime_completed" in event_types
    assert "approval_requested" not in event_types


def test_chat_context_meter_returns_real_counts(tmp_path):
    client, _ = make_client(tmp_path)
    state = client.get("/api/state").json()
    project = state["projects"][0]
    chat_id = project["chats"][0]["id"]
    client.post(f"/api/chats/{chat_id}/messages", json={"role": "user", "content": "abc"})
    client.post(f"/api/projects/{project['id']}/context", json={"content": "context text"})

    response = client.get(f"/api/chats/{chat_id}/context-meter")

    assert response.status_code == 200
    data = response.json()
    assert data["used_chars"] >= len("abc") + len("context text")
    assert data["limit_chars"] > data["used_chars"]
    assert 0 < data["percent"] <= 100


