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

def test_everyday_workspace_starts_empty_and_exposes_next_action(tmp_path):
    client, _ = make_client(tmp_path)

    response = client.get("/api/everyday")

    assert response.status_code == 200
    data = response.json()
    assert data["today"] == []
    assert data["inbox"] == []
    assert data["waiting"] == []
    assert data["later"] == []
    assert data["open_loops"] == []
    assert data["next_action"] == {"title": "Zachyť prvú vec do Inboxu", "source": "empty"}


def test_can_quick_capture_today_item_and_complete_it(tmp_path):
    client, _ = make_client(tmp_path)

    created = client.post("/api/everyday/items", json={"title": "Otestovať Helm UI", "bucket": "today", "kind": "task", "priority": 1})

    assert created.status_code == 201
    item = created.json()
    assert item["title"] == "Otestovať Helm UI"
    assert item["bucket"] == "today"
    assert item["status"] == "open"
    assert item["project_id"] is None

    listed = client.get("/api/everyday").json()
    assert [row["title"] for row in listed["today"]] == ["Otestovať Helm UI"]
    assert listed["next_action"]["title"] == "Otestovať Helm UI"

    done = client.patch(f"/api/everyday/items/{item['id']}", json={"status": "done"})

    assert done.status_code == 200
    assert done.json()["status"] == "done"
    assert client.get("/api/everyday").json()["today"] == []


def test_everyday_item_can_be_project_linked_without_becoming_project_task(tmp_path):
    client, _ = make_client(tmp_path)
    helm = next(project for project in client.get("/api/state").json()["projects"] if project["slug"] == "helm")

    created = client.post("/api/everyday/items", json={"title": "Nápad na M9+", "bucket": "inbox", "kind": "note", "project_id": helm["id"]})

    assert created.status_code == 201
    item = created.json()
    assert item["project_id"] == helm["id"]
    assert item["project_name"] == "Helm"
    workspace = client.get(f"/api/projects/{helm['id']}/workspace").json()
    assert "Nápad na M9+" not in [task["title"] for task in workspace["tasks"]]


def test_everyday_rejects_unknown_bucket_and_missing_item(tmp_path):
    client, _ = make_client(tmp_path)

    bad = client.post("/api/everyday/items", json={"title": "bad", "bucket": "project"})
    blank = client.post("/api/everyday/items", json={"title": "   ", "bucket": "inbox"})
    missing = client.patch("/api/everyday/items/9999", json={"status": "done"})

    assert bad.status_code == 422
    assert blank.status_code == 422
    assert missing.status_code == 404


