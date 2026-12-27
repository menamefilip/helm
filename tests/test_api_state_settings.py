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

def test_state_returns_helm_only_seeded_project_and_modes(tmp_path):
    client, _ = make_client(tmp_path)

    response = client.get("/api/state")

    assert response.status_code == 200
    data = response.json()
    assert data["modes"] == ["learning", "work", "sideproject"]
    assert [project["slug"] for project in data["projects"]] == ["helm"]
    assert data["projects"][0]["name"] == "Helm"
    assert data["active_project_slug"] == "helm"


def test_mock_seed_cleanup_preserves_projects_with_user_data(tmp_path):
    db_path = tmp_path / "workspace.db"
    init_db(db_path)
    with connect(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO projects(name, slug, description, root_path, mode_default) VALUES (?, ?, ?, ?, ?)",
            ("ESP32 Pentest", "esp32-pentest", "Práca", "", "work"),
        )
        project_id = cur.lastrowid
        chat = conn.execute("INSERT INTO chats(project_id, title, mode) VALUES (?, ?, ?)", (project_id, "Main", "work"))
        conn.execute("INSERT INTO messages(chat_id, role, content) VALUES (?, ?, ?)", (chat.lastrowid, "user", "real data"))

    init_db(db_path)

    with connect(db_path) as conn:
        preserved = conn.execute("SELECT * FROM projects WHERE slug = 'esp32-pentest'").fetchone()
        assert preserved is not None
        assert conn.execute("SELECT COUNT(*) AS c FROM messages").fetchone()["c"] == 1


def test_state_can_filter_projects_by_mode(tmp_path):
    client, _ = make_client(tmp_path)

    learning = client.get("/api/state", params={"mode": "learning"})
    sideproject = client.get("/api/state", params={"mode": "sideproject"})

    assert learning.status_code == 200
    assert learning.json()["projects"] == []
    assert learning.json()["active_project_slug"] is None
    assert sideproject.status_code == 200
    assert [project["slug"] for project in sideproject.json()["projects"]] == ["helm"]


def test_settings_expose_and_persist_appearance_theme(tmp_path):
    client, _ = make_client(tmp_path)

    initial = client.get("/api/settings")
    assert initial.status_code == 200
    assert initial.json()["theme_id"] == "helm-default"
    assert initial.json()["themes"] == [
        {"id": "helm-default", "name": "Helm Default"},
        {"id": "helm-rpg", "name": "Helm RPG"},
    ]

    updated = client.patch("/api/settings", json={"theme_id": "helm-rpg"})
    assert updated.status_code == 200
    assert updated.json()["theme_id"] == "helm-rpg"
    assert updated.json()["safety_policy_enabled"] is True
    assert client.get("/api/settings").json()["theme_id"] == "helm-rpg"

    invalid = client.patch("/api/settings", json={"theme_id": "unknown-theme"})
    assert invalid.status_code == 422


