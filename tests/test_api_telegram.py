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

def test_telegram_inbox_local_capture_creates_everyday_item_without_external_send(tmp_path):
    client, _ = make_client(tmp_path)
    chat_id = client.get("/api/state").json()["projects"][0]["chats"][0]["id"]

    created = client.post(
        "/api/telegram/inbox",
        json={
            "source": "helm_ui_simulation",
            "sender_name": "Telegram local simulation",
            "content": "Zapíš tréningový postreh\nDruhá veta",
            "chat_id": chat_id,
            "metadata": {"local_only": True, "dry_run": True},
        },
    )

    assert created.status_code == 201
    inbox = created.json()
    assert inbox["status"] == "new"
    assert inbox["metadata"] == {"local_only": True, "dry_run": True}

    captured = client.post(f"/api/telegram/inbox/{inbox['id']}/capture", json={"bucket": "today"})

    assert captured.status_code == 201
    payload = captured.json()
    assert payload["inbox_item"]["status"] == "captured"
    assert payload["everyday_item"]["title"] == "Zapíš tréningový postreh"
    assert payload["everyday_item"]["bucket"] == "today"
    sync = client.get("/api/telegram/sync").json()
    assert sync["mode"] == "practical_autonomy_read_only"
    assert sync["external_send"] == "blocked_until_explicit_approval"
    assert sync["counts"]["inbox_new"] == 0


def test_telegram_outbox_drafts_are_local_only_and_editable(tmp_path):
    client, _ = make_client(tmp_path)
    chat_id = client.get("/api/state").json()["projects"][0]["chats"][0]["id"]

    created = client.post(
        "/api/telegram/outbox",
        json={"content": "Lokálny draft pre Telegram", "target_label": "Telegram Home", "chat_id": chat_id},
    )

    assert created.status_code == 201
    draft = created.json()
    assert draft["status"] == "draft"
    assert draft["external_send"] == "blocked_until_explicit_approval"
    assert draft["metadata"]["external_send_blocked"] is True

    updated = client.patch(f"/api/telegram/outbox/{draft['id']}", json={"status": "ready", "target_label": "Telegram Home draft"})

    assert updated.status_code == 200
    assert updated.json()["status"] == "ready"
    assert updated.json()["target_label"] == "Telegram Home draft"
    sync = client.get("/api/telegram/sync").json()
    assert sync["counts"]["outbox_draft"] == 0
    assert sync["outbox"][0]["external_send"] == "blocked_until_explicit_approval"


def test_run_telegram_report_creates_report_message_and_outbox_draft(tmp_path):
    client, _ = make_client(tmp_path)
    chat_id = client.get("/api/state").json()["projects"][0]["chats"][0]["id"]
    run = client.post(f"/api/chats/{chat_id}/runs", json={"prompt": "Sprav Helm M12 sync report"}).json()

    response = client.post(
        f"/api/runs/{run['id']}/telegram-report",
        json={"target_label": "Telegram Home (draft)", "include_artifact_path": True},
    )

    assert response.status_code == 201
    payload = response.json()
    assert payload["external_send"] == "blocked_until_explicit_approval"
    assert payload["message"]["role"] == "report"
    assert "Local draft only" in payload["message"]["content"]
    outbox = payload["outbox_item"]
    assert outbox["kind"] == "run_report"
    assert outbox["status"] == "draft"
    assert outbox["run_id"] == run["id"]
    assert outbox["message_id"] == payload["message"]["id"]
    assert outbox["metadata"]["requires_explicit_approval"] is True
    events = client.get(f"/api/runs/{run['id']}/events").json()["events"]
    assert "telegram_report_drafted" in [event["type"] for event in events]


def test_telegram_sync_rejects_blank_null_duplicate_and_repeat_capture_edges(tmp_path):
    client, _ = make_client(tmp_path)

    blank = client.post("/api/telegram/inbox", json={"content": "   "})
    assert blank.status_code == 422

    created = client.post(
        "/api/telegram/inbox",
        json={"content": "External duplicate", "external_chat_id": "chat-1", "external_message_id": "msg-1"},
    )
    assert created.status_code == 201
    duplicate = client.post(
        "/api/telegram/inbox",
        json={"content": "External duplicate retry", "external_chat_id": "chat-1", "external_message_id": "msg-1"},
    )
    assert duplicate.status_code == 409

    null_status = client.patch(f"/api/telegram/inbox/{created.json()['id']}", json={"status": None})
    assert null_status.status_code == 400

    first_capture = client.post(f"/api/telegram/inbox/{created.json()['id']}/capture", json={"bucket": "inbox"})
    second_capture = client.post(f"/api/telegram/inbox/{created.json()['id']}/capture", json={"bucket": "today"})
    assert first_capture.status_code == 201
    assert second_capture.status_code == 200
    assert second_capture.json()["everyday_item"]["id"] == first_capture.json()["everyday_item"]["id"]

    outbox = client.post(
        "/api/telegram/outbox",
        json={"content": "Cannot weaken metadata", "metadata": {"external_send_blocked": False}},
    )
    assert outbox.status_code == 201
    assert outbox.json()["metadata"]["external_send_blocked"] is True
    assert outbox.json()["metadata"]["local_only"] is True
    outbox_null = client.patch(f"/api/telegram/outbox/{outbox.json()['id']}", json={"content": None})
    assert outbox_null.status_code == 400


def test_telegram_sync_exposes_practical_autonomy_read_status_and_blocks_send(tmp_path):
    client, _ = make_client(tmp_path)

    sync = client.get("/api/telegram/sync")

    assert sync.status_code == 200
    payload = sync.json()
    assert payload["mode"] == "practical_autonomy_read_only"
    assert payload["auto_sync"]["enabled"] is True
    assert payload["auto_sync"]["read_allowed"] is True
    assert payload["auto_sync"]["auto_send_allowed"] is False
    assert payload["external_send"] == "blocked_until_explicit_approval"

    updated = client.patch("/api/telegram/sync/settings", json={"auto_sync_enabled": False, "sync_interval_seconds": 180})
    assert updated.status_code == 200
    assert updated.json()["auto_sync"]["enabled"] is False
    assert updated.json()["auto_sync"]["interval_seconds"] == 180
    assert updated.json()["auto_sync"]["auto_send_allowed"] is False


def test_telegram_state_sync_script_allows_only_configured_user_and_dedupes(tmp_path):
    import os
    import sqlite3
    import subprocess
    import sys

    hermes_db = tmp_path / "hermes_state.db"
    helm_db = tmp_path / "workspace.db"
    init_db(helm_db)
    with sqlite3.connect(hermes_db) as conn:
        conn.execute("CREATE TABLE sessions(id TEXT PRIMARY KEY, source TEXT, user_id TEXT)")
        conn.execute(
            """
            CREATE TABLE messages(
                id INTEGER PRIMARY KEY, session_id TEXT, role TEXT, content TEXT,
                timestamp REAL, platform_message_id TEXT
            )
            """
        )
        conn.execute("INSERT INTO sessions(id, source, user_id) VALUES ('allowed', 'telegram', '7105254438')")
        conn.execute("INSERT INTO sessions(id, source, user_id) VALUES ('other', 'telegram', '999')")
        conn.execute("INSERT INTO messages(id, session_id, role, content, timestamp, platform_message_id) VALUES (1, 'allowed', 'user', 'Allowed message', 1700000000, 'a1')")
        conn.execute("INSERT INTO messages(id, session_id, role, content, timestamp, platform_message_id) VALUES (2, 'other', 'user', 'Other message', 1700000001, 'o1')")

    env = os.environ.copy()
    env.update({
        "HERMES_STATE_DB": str(hermes_db),
        "BOB_WORKSPACE_DB": str(helm_db),
        "HELM_TELEGRAM_ALLOWED_USER_ID": "7105254438",
        "HELM_TELEGRAM_SYNC_BATCH_LIMIT": "bad-int",
    })
    script_path = Path.home() / ".hermes" / "scripts" / "helm_telegram_state_sync.py"
    if not script_path.exists():
        import pytest as _pytest
        _pytest.skip("helm_telegram_state_sync.py not present (local-only script)")
    script = str(script_path)
    first = subprocess.run([sys.executable, script], env=env, text=True, capture_output=True, check=True)
    assert "Synced 1" in first.stdout
    second = subprocess.run([sys.executable, script], env=env, text=True, capture_output=True, check=True)
    assert second.stdout == ""

    with sqlite3.connect(helm_db) as conn:
        rows = conn.execute("SELECT external_message_id, content FROM telegram_inbox ORDER BY id").fetchall()
        assert rows == [("a1", "Allowed message")]
        status = conn.execute("SELECT value FROM app_settings WHERE key='telegram_last_sync_status'").fetchone()[0]
        assert status == "ok"


# ── M15a — Persistent project run summaries ──────────────────────────────


