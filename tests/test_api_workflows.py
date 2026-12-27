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

def test_team_workflow_can_create_steps_advance_and_appear_in_context(tmp_path):
    client, _ = make_client(tmp_path)
    state = client.get("/api/state").json()
    project_id = state["projects"][0]["id"]
    chat_id = state["projects"][0]["chats"][0]["id"]
    run = client.post(f"/api/chats/{chat_id}/runs", json={"prompt": "TEAM workflow smoke"}).json()

    created = client.post(
        f"/api/projects/{project_id}/team-workflows",
        json={"title": "M12.5 Practical Autonomy", "chat_id": chat_id, "run_id": run["id"]},
    )
    assert created.status_code == 201
    workflow = created.json()
    assert workflow["status"] == "active"
    assert workflow["steps"] == []

    step = client.post(
        f"/api/team-workflows/{workflow['id']}/steps",
        json={"role": "reviewer", "title": "Verify no auto-send", "status": "active"},
    )
    assert step.status_code == 201
    assert step.json()["role"] == "reviewer"

    advanced = client.patch(f"/api/team-workflows/{workflow['id']}/steps/{step.json()['id']}", json={"status": "done"})
    assert advanced.status_code == 200
    assert advanced.json()["status"] == "done"

    listed = client.get(f"/api/projects/{project_id}/team-workflows").json()["workflows"]
    assert listed[0]["steps"][0]["status"] == "done"

    packet = client.get(f"/api/chats/{chat_id}/context-packet").json()
    sections = {section["key"]: section["content"] for section in packet["sections"]}
    assert "team" in sections
    assert "M12.5 Practical Autonomy" in sections["team"]
    assert "Verify no auto-send" in sections["team"]

    events = client.get(f"/api/runs/{run['id']}/events").json()["events"]
    event_types = [event["type"] for event in events]
    assert "team_workflow_created" in event_types
    assert "team_workflow_step_updated" in event_types


def test_team_workflow_template_initializes_m14_roles_and_verification_boundary(tmp_path):
    client, _ = make_client(tmp_path)
    state = client.get("/api/state").json()
    project_id = state["projects"][0]["id"]
    chat_id = state["projects"][0]["chats"][0]["id"]
    run = client.post(f"/api/chats/{chat_id}/runs", json={"prompt": "Build TEAM workflow skeleton"}).json()

    response = client.post(
        f"/api/runs/{run['id']}/team-workflow-template",
        json={"title": "M14 TEAM workflow", "project_id": project_id},
    )

    assert response.status_code == 201
    workflow = response.json()
    assert workflow["run_id"] == run["id"]
    assert workflow["chat_id"] == chat_id
    assert workflow["current_role"] == "planner"
    steps = workflow["steps"]
    assert [step["role"] for step in steps] == ["planner", "executor", "reviewer", "verifier"]
    assert [step["status"] for step in steps] == ["active", "pending", "pending", "pending"]
    assert "Self-report" in steps[2]["notes"]
    assert "verified evidence" in steps[3]["notes"]

    events = client.get(f"/api/runs/{run['id']}/events").json()["events"]
    payloads = [json.loads(event["payload_json"]) for event in events if event["type"] == "team_workflow_template_initialized"]
    assert payloads[-1]["workflow_id"] == workflow["id"]
    assert payloads[-1]["roles"] == ["planner", "executor", "reviewer", "verifier"]

    executor_step = next(step for step in steps if step["role"] == "executor")
    updated = client.patch(
        f"/api/team-workflows/{workflow['id']}/steps/{executor_step['id']}",
        json={"status": "active"},
    )
    assert updated.status_code == 200
    listed = client.get(f"/api/projects/{project_id}/team-workflows", params={"status": "all"}).json()["workflows"]
    current = next(item for item in listed if item["id"] == workflow["id"])
    assert current["current_role"] == "executor"
    step_statuses = {step["role"]: step["status"] for step in current["steps"]}
    assert step_statuses["planner"] == "pending"
    assert step_statuses["executor"] == "active"

    renamed = client.patch(
        f"/api/team-workflows/{workflow['id']}/steps/{executor_step['id']}",
        json={"role": "reviewer"},
    )
    assert renamed.status_code == 200
    listed = client.get(f"/api/projects/{project_id}/team-workflows", params={"status": "all"}).json()["workflows"]
    current = next(item for item in listed if item["id"] == workflow["id"])
    assert current["current_role"] == "reviewer"

    created = client.post(
        f"/api/team-workflows/{workflow['id']}/steps",
        json={"role": "verifier", "title": "Final verification", "status": "active", "sort_order": 99},
    )
    assert created.status_code == 201
    listed = client.get(f"/api/projects/{project_id}/team-workflows", params={"status": "all"}).json()["workflows"]
    current = next(item for item in listed if item["id"] == workflow["id"])
    assert current["current_role"] == "verifier"
    active_steps = [step for step in current["steps"] if step["status"] == "active"]
    assert len(active_steps) == 1

    completed_active = client.patch(
        f"/api/team-workflows/{workflow['id']}/steps/{active_steps[0]['id']}",
        json={"status": "done"},
    )
    assert completed_active.status_code == 200
    listed = client.get(f"/api/projects/{project_id}/team-workflows", params={"status": "all"}).json()["workflows"]
    current = next(item for item in listed if item["id"] == workflow["id"])
    assert current["current_role"] == "lead"
    assert all(step["status"] != "active" for step in current["steps"])


def test_team_workflow_steps_track_agent_task_execution_bridge(tmp_path):
    client, _ = make_client(tmp_path)
    state = client.get("/api/state").json()
    project_id = state["projects"][0]["id"]
    chat_id = state["projects"][0]["chats"][0]["id"]
    run = client.post(f"/api/chats/{chat_id}/runs", json={"prompt": "M14c execution bridge"}).json()
    workflow = client.post(
        f"/api/runs/{run['id']}/team-workflow-template",
        json={"title": "M14c TEAM execution bridge", "project_id": project_id},
    ).json()
    executor = next(step for step in workflow["steps"] if step["role"] == "executor")

    assert executor["agent_goal"] == "Implement or execute assigned work"
    assert executor["agent_status"] == "queued"
    assert executor["self_report"] == ""
    assert executor["verified_evidence"] == ""

    updated = client.patch(
        f"/api/team-workflows/{workflow['id']}/steps/{executor['id']}",
        json={
            "status": "done",
            "agent_status": "done",
            "self_report": "Executor says the bridge is wired.",
            "verified_evidence": "pytest tests/test_api.py::test_team_workflow_steps_track_agent_task_execution_bridge -q",
        },
    )

    assert updated.status_code == 200
    step = updated.json()
    assert step["status"] == "done"
    assert step["agent_status"] == "done"
    assert "Executor says" in step["self_report"]
    assert "pytest" in step["verified_evidence"]

    listed = client.get(f"/api/projects/{project_id}/team-workflows", params={"status": "all"}).json()["workflows"]
    listed_executor = next(step for step in listed[0]["steps"] if step["role"] == "executor")
    assert listed_executor["self_report"].startswith("Executor says")
    assert listed_executor["verified_evidence"].startswith("pytest")

    events = client.get(f"/api/runs/{run['id']}/events").json()["events"]
    update_payloads = [json.loads(event["payload_json"]) for event in events if event["type"] == "team_workflow_step_updated"]
    assert "self_report" not in update_payloads[-1]
    assert "verified_evidence" not in update_payloads[-1]
    assert update_payloads[-1]["self_report_present"] is True
    assert update_payloads[-1]["verified_evidence_present"] is True
    agent_payloads = [json.loads(event["payload_json"]) for event in events if event["type"] == "team_agent_task_updated"]
    assert agent_payloads[-1]["step_id"] == executor["id"]
    assert agent_payloads[-1]["agent_status"] == "done"
    assert agent_payloads[-1]["self_report_present"] is True
    assert agent_payloads[-1]["verified_evidence_present"] is True


