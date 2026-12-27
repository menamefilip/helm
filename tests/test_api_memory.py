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

def test_memory_items_can_be_created_listed_and_added_to_context_packet(tmp_path):
    client, _ = make_client(tmp_path)
    state = client.get("/api/state").json()
    project_id = state["projects"][0]["id"]
    chat_id = state["projects"][0]["chats"][0]["id"]

    created = client.post(
        "/api/memory",
        json={
            "scope": "project",
            "kind": "decision",
            "content": "Telegram is the primary low-friction capture surface.",
            "project_id": project_id,
            "chat_id": chat_id,
            "source": "telegram",
            "confidence": 4,
        },
    )

    assert created.status_code == 201
    item = created.json()
    assert item["status"] == "active"
    assert item["metadata"] == {}

    listed = client.get("/api/memory", params={"project_id": project_id}).json()["items"]
    assert [row["content"] for row in listed] == ["Telegram is the primary low-friction capture surface."]

    packet = client.get(f"/api/chats/{chat_id}/context-packet").json()
    sections = {section["key"]: section["content"] for section in packet["sections"]}
    assert "memory" in sections
    assert "Telegram is the primary" in sections["memory"]

    archived = client.patch(f"/api/memory/{item['id']}", json={"status": "archived"})
    assert archived.status_code == 200
    packet_after_archive = client.get(f"/api/chats/{chat_id}/context-packet").json()
    sections_after_archive = {section["key"]: section["content"] for section in packet_after_archive["sections"]}
    assert "Telegram is the primary" not in sections_after_archive["memory"]


def test_memory_rejects_invalid_scope_blank_content_and_cross_project_chat(tmp_path):
    client, _ = make_client(tmp_path)
    state = client.get("/api/state").json()
    project_id = state["projects"][0]["id"]
    other = client.post("/api/projects", json={"name": "Other", "mode_default": "work"}).json()
    other_state = client.get("/api/state").json()
    other_chat_id = next(project for project in other_state["projects"] if project["id"] == other["id"])["chats"][0]["id"]

    assert client.post("/api/memory", json={"content": "x", "scope": "invalid"}).status_code == 422
    assert client.post("/api/memory", json={"content": "   "}).status_code == 422
    cross = client.post(
        "/api/memory",
        json={"content": "Cross project should fail", "project_id": project_id, "chat_id": other_chat_id},
    )
    assert cross.status_code == 400


def test_memory_update_rejects_cross_project_link_after_partial_patch(tmp_path):
    client, _ = make_client(tmp_path)
    state = client.get("/api/state").json()
    project_a = state["projects"][0]
    project_b = client.post("/api/projects", json={"name": "Memory Other", "mode_default": "work"}).json()
    state = client.get("/api/state").json()
    chat_b = next(project for project in state["projects"] if project["id"] == project_b["id"])["chats"][0]

    memory = client.post(
        "/api/memory",
        json={"content": "B-linked memory", "chat_id": chat_b["id"], "scope": "chat", "kind": "decision"},
    )
    assert memory.status_code == 201

    cross_patch = client.patch(f"/api/memory/{memory.json()['id']}", json={"project_id": project_a["id"]})
    assert cross_patch.status_code == 400


