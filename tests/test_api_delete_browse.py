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

def test_delete_chat_removes_chat_and_messages(tmp_path):
    """DELETE /api/projects/{id}/chats/{id} must cascade to messages/runs."""
    client, _ = make_client(tmp_path)
    state = client.get("/api/state").json()
    project_id = state["projects"][0]["id"]
    chat_id = state["projects"][0]["chats"][0]["id"]

    # Create a second chat to delete
    new_chat = client.post(f"/api/projects/{project_id}/chats", json={"title": "Doomed"}).json()
    new_id = new_chat["id"]

    resp = client.delete(f"/api/projects/{project_id}/chats/{new_id}")
    assert resp.status_code == 200
    assert resp.json()["deleted"] is True

    # Original chat must still exist
    state2 = client.get("/api/state").json()
    remaining = [c["id"] for p in state2["projects"] for c in p["chats"]]
    assert chat_id in remaining
    assert new_id not in remaining


def test_delete_project_cascades_to_all_chats(tmp_path):
    """DELETE /api/projects/{id} must remove project and all its chats."""
    client, _ = make_client(tmp_path)
    state = client.get("/api/state").json()
    project_id = state["projects"][0]["id"]

    resp = client.delete(f"/api/projects/{project_id}")
    assert resp.status_code == 200
    assert resp.json()["deleted"] is True

    state2 = client.get("/api/state").json()
    ids = [p["id"] for p in state2["projects"]]
    assert project_id not in ids


def test_browse_lists_subdirectories(tmp_path, monkeypatch):
    """GET /api/browse should list subdirectories of a given path."""
    # Create a test directory structure inside home (browse is restricted to home)
    test_dir = tmp_path / "browse_test"
    test_dir.mkdir()
    (test_dir / "sub1").mkdir()
    (test_dir / "sub2").mkdir()
    (test_dir / "file.txt").write_text("not a dir")

    # Make the app think tmp_path is inside home
    monkeypatch.setattr("app.main.Path.home", classmethod(lambda cls: tmp_path))

    client, _ = make_client(tmp_path)
    resp = client.get("/api/browse", params={"path": str(test_dir)})
    assert resp.status_code == 200
    data = resp.json()
    assert data["path"] == str(test_dir)
    names = [d["name"] for d in data["directories"]]
    assert "sub1" in names
    assert "sub2" in names
    assert "file.txt" not in names


def test_browse_blocks_paths_outside_home(tmp_path, monkeypatch):
    """GET /api/browse must reject paths outside home directory."""
    # Set home to tmp_path, then try to access /etc which is outside
    monkeypatch.setattr("app.main.Path.home", classmethod(lambda cls: tmp_path))

    client, _ = make_client(tmp_path)
    resp = client.get("/api/browse", params={"path": "/etc"})
    assert resp.status_code == 403


def test_browse_allows_home_path_behind_symlink(tmp_path, monkeypatch):
    """Resolve both HOME and the requested path before containment checks."""
    real_home = tmp_path / "real-home"
    real_home.mkdir()
    project = real_home / "project"
    project.mkdir()
    home_alias = tmp_path / "home-link"
    home_alias.symlink_to(real_home, target_is_directory=True)
    monkeypatch.setattr("app.main.Path.home", classmethod(lambda cls: home_alias))

    client, _ = make_client(tmp_path)
    response = client.get("/api/browse", params={"path": str(home_alias / "project")})

    assert response.status_code == 200
    assert response.json()["path"] == str(project)


def test_browse_rejects_symlink_escape(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    escape = home / "outside-link"
    escape.symlink_to(outside, target_is_directory=True)
    monkeypatch.setattr("app.main.Path.home", classmethod(lambda cls: home))

    client, _ = make_client(tmp_path)
    response = client.get("/api/browse", params={"path": str(escape)})

    assert response.status_code == 403


def test_open_existing_folder_registers_project(tmp_path, monkeypatch):
    """POST /api/projects/open should register an existing directory as a project."""
    # Create an existing directory to open
    existing = tmp_path / "my-existing-project"
    existing.mkdir()
    (existing / "README.md").write_text("# My Project")

    # Make the app think tmp_path is inside home
    monkeypatch.setattr("app.main.Path.home", classmethod(lambda cls: tmp_path))

    client, _ = make_client(tmp_path)
    resp = client.post("/api/projects/open", json={
        "path": str(existing),
        "name": "Môj existujúci projekt",
        "mode_default": "work",
    })
    assert resp.status_code == 201
    project = resp.json()
    assert project["name"] == "Môj existujúci projekt"
    assert project["slug"] == "môj-existujúci-projekt"
    assert project["root_path"] == str(existing)
    # Should have a Main chat
    state = client.get("/api/state").json()
    found = next((p for p in state["projects"] if p["slug"] == "môj-existujúci-projekt"), None)
    assert found is not None
    assert [c["title"] for c in found["chats"]] == ["Main"]


def test_open_existing_folder_defaults_name_to_dir_name(tmp_path, monkeypatch):
    """POST /api/projects/open should use directory name if no name given."""
    existing = tmp_path / "auto-named"
    existing.mkdir()

    # Make the app think tmp_path is inside home
    monkeypatch.setattr("app.main.Path.home", classmethod(lambda cls: tmp_path))

    client, _ = make_client(tmp_path)
    resp = client.post("/api/projects/open", json={"path": str(existing)})
    assert resp.status_code == 201
    assert resp.json()["name"] == "auto-named"


def test_open_existing_folder_rejects_nonexistent_path(tmp_path, monkeypatch):
    """POST /api/projects/open must reject paths that don't exist."""
    monkeypatch.setattr("app.main.Path.home", classmethod(lambda cls: tmp_path))

    client, _ = make_client(tmp_path)
    resp = client.post("/api/projects/open", json={"path": str(tmp_path / "nonexistent")})
    assert resp.status_code == 404


def test_open_existing_folder_rejects_path_outside_home(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    monkeypatch.setattr("app.main.Path.home", classmethod(lambda cls: home))

    client, _ = make_client(tmp_path)
    resp = client.post("/api/projects/open", json={"path": str(outside)})

    assert resp.status_code == 403


def test_open_existing_folder_rejects_home_directory(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setattr("app.main.Path.home", classmethod(lambda cls: home))

    client, _ = make_client(tmp_path)
    resp = client.post("/api/projects/open", json={"path": str(home)})

    assert resp.status_code == 403


def test_open_existing_folder_rejects_symlink_escape(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    link = home / "linked-project"
    link.symlink_to(outside, target_is_directory=True)
    monkeypatch.setattr("app.main.Path.home", classmethod(lambda cls: home))

    client, _ = make_client(tmp_path)
    resp = client.post("/api/projects/open", json={"path": str(link)})

    assert resp.status_code == 403


def test_delete_project_preserves_opened_folder_contents(tmp_path, monkeypatch):
    home = tmp_path / "home"
    existing = home / "imported-project"
    existing.mkdir(parents=True)
    marker = existing / "keep.txt"
    marker.write_text("user data", encoding="utf-8")
    monkeypatch.setattr("app.main.Path.home", classmethod(lambda cls: home))

    client, _ = make_client(tmp_path)
    opened = client.post("/api/projects/open", json={"path": str(existing)})
    assert opened.status_code == 201

    deleted = client.delete(f"/api/projects/{opened.json()['id']}")

    assert deleted.status_code == 200
    assert marker.read_text(encoding="utf-8") == "user data"


def test_new_chat_gets_unique_session_id(tmp_path):
    """Each new chat must receive a unique hermes_session_id."""
    client, _ = make_client(tmp_path)
    state = client.get("/api/state").json()
    project_id = state["projects"][0]["id"]

    chat1 = client.post(f"/api/projects/{project_id}/chats", json={"title": "Chat A"}).json()
    chat2 = client.post(f"/api/projects/{project_id}/chats", json={"title": "Chat B"}).json()

    assert chat1["hermes_session_id"]
    assert chat2["hermes_session_id"]
    assert chat1["hermes_session_id"] != chat2["hermes_session_id"]


