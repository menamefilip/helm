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

def test_context_packet_minimal_chat_has_deterministic_sections(tmp_path):
    client, _ = make_client(tmp_path)
    project = client.get("/api/state").json()["projects"][0]
    chat = project["chats"][0]

    response = client.get(f"/api/chats/{chat['id']}/context-packet")

    assert response.status_code == 200
    data = response.json()
    assert data["chat_id"] == chat["id"]
    assert data["project_id"] == project["id"]
    assert data["char_count"] == len(data["packet_markdown"])
    assert data["char_count"] <= data["max_chars"]
    assert [section["key"] for section in data["sections"]] == [
        "identity",
        "project",
        "memory",
        "team",
        "goals",
        "daily",
        "recent_messages",
        "runs",
        "safety",
        "files",
    ]
    assert "Safety policy: ON" in data["packet_markdown"]
    assert "Ask before external action" in data["packet_markdown"]


def test_context_packet_includes_goal_hierarchy_and_daily_focus(tmp_path):
    client, _ = make_client(tmp_path)
    project = client.get("/api/state", params={"mode": "sideproject"}).json()["projects"][0]
    chat_id = project["chats"][0]["id"]
    vision = client.post("/api/goals/visions", json={"title": "AI/IT smer", "body": "Build useful AI systems."}).json()
    outcome = client.post(
        f"/api/projects/{project['id']}/goals",
        json={"title": "Helm použiteľný každý deň", "horizon": "outcome", "vision_id": vision["id"]},
    ).json()
    weekly = client.post(
        f"/api/projects/{project['id']}/goals",
        json={"title": "M13-light context packet", "horizon": "week", "parent_goal_id": outcome["id"], "vision_id": vision["id"]},
    ).json()
    client.put("/api/daily-plan/2026-06-07", json={"focus": "Context Engine Minimum", "notes": "Keep it deterministic."})
    everyday = client.post(
        "/api/everyday/items",
        json={"title": "Verify context packet", "bucket": "today", "project_id": project["id"], "goal_id": weekly["id"]},
    ).json()
    client.post(
        "/api/daily-plan/2026-06-07/items",
        json={"title": "Write RED tests", "goal_id": weekly["id"], "everyday_item_id": everyday["id"]},
    )

    response = client.get(f"/api/chats/{chat_id}/context-packet", params={"date": "2026-06-07"})

    assert response.status_code == 200
    packet = response.json()["packet_markdown"]
    assert "Vision: AI/IT smer" in packet
    assert "[outcome] Helm použiteľný každý deň" in packet
    assert "[week] M13-light context packet" in packet
    assert "parent: Helm použiteľný každý deň" in packet
    assert "Focus: Context Engine Minimum" in packet
    assert "Write RED tests" in packet
    assert "Verify context packet" in packet


def test_context_packet_includes_recent_messages_runs_and_excludes_artifact_contents(tmp_path):
    client, _ = make_client(tmp_path)
    chat_id = client.get("/api/state").json()["projects"][0]["chats"][0]["id"]
    client.post(f"/api/chats/{chat_id}/messages", json={"role": "user", "content": "Please inspect secrets"})
    client.post(f"/api/chats/{chat_id}/messages", json={"role": "assistant", "content": "I will inspect safely."})
    run = client.post(f"/api/chats/{chat_id}/runs", json={"prompt": "Generate artifact"}).json()
    output = Path(run["artifact_path"]) / "output.md"
    output.write_text("RAW_ARTIFACT_SECRET_SHOULD_NOT_LEAK", encoding="utf-8")

    response = client.get(f"/api/chats/{chat_id}/context-packet")

    assert response.status_code == 200
    packet = response.json()["packet_markdown"]
    assert "user: Please inspect secrets" in packet
    assert "assistant: I will inspect safely." in packet
    assert f"Run #{run['id']}" in packet
    assert run["artifact_path"] in packet
    assert "RAW_ARTIFACT_SECRET_SHOULD_NOT_LEAK" not in packet


def test_context_packet_respects_max_chars_and_invalid_chat_returns_404(tmp_path):
    client, _ = make_client(tmp_path)
    chat_id = client.get("/api/state").json()["projects"][0]["chats"][0]["id"]
    client.post(f"/api/chats/{chat_id}/messages", json={"role": "user", "content": "x" * 5000})

    capped = client.get(f"/api/chats/{chat_id}/context-packet", params={"max_chars": 800})
    missing = client.get("/api/chats/999999/context-packet")

    assert capped.status_code == 200
    data = capped.json()
    assert data["max_chars"] == 800
    assert data["char_count"] == len(data["packet_markdown"])
    assert data["char_count"] <= 800
    assert len("\n".join(section["content"] for section in data["sections"])) <= 800
    assert "truncated" in data["packet_markdown"].lower()
    assert missing.status_code == 404


def test_context_packet_include_flags_and_invalid_date(tmp_path):
    client, _ = make_client(tmp_path)
    chat_id = client.get("/api/state").json()["projects"][0]["chats"][0]["id"]
    client.post(f"/api/chats/{chat_id}/messages", json={"role": "user", "content": "visible only when included"})
    client.post(f"/api/chats/{chat_id}/runs", json={"prompt": "visible run only when included"})

    response = client.get(
        f"/api/chats/{chat_id}/context-packet",
        params={"include_recent_messages": "false", "include_runs": "false"},
    )
    invalid_date = client.get(f"/api/chats/{chat_id}/context-packet", params={"date": "2026-99-99"})

    assert response.status_code == 200
    sections = {section["key"]: section["content"] for section in response.json()["sections"]}
    assert sections["recent_messages"] == "Skipped by request."
    assert sections["runs"] == "Skipped by request."
    assert "visible only when included" not in response.json()["packet_markdown"]
    assert "visible run only when included" not in response.json()["packet_markdown"]
    assert invalid_date.status_code == 400


