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

def test_default_runtime_command_uses_helmdev_profile_alias(monkeypatch):
    monkeypatch.delenv("HELM_RUNTIME_COMMAND", raising=False)

    assert _runtime_command() == ("helmdev", "-t", "file,terminal", "-z")


def test_helmdev_runtime_env_override_gets_required_tools(monkeypatch):
    monkeypatch.setenv("HELM_RUNTIME_COMMAND", "helmdev -z")

    assert _runtime_command() == ("helmdev", "-t", "file,terminal", "-z")


def test_helmdev_explicit_toolset_overrides_are_preserved(monkeypatch):
    for option in ("-t file,terminal", "--toolsets file,terminal", "-t=file,terminal", "--toolsets=file,terminal"):
        command = ("helmdev", *option.split(), "-z")
        monkeypatch.setenv("HELM_RUNTIME_COMMAND", " ".join(command))
        assert _runtime_command() == command


def test_helmdev_toolset_flags_append_when_query_flag_is_missing(monkeypatch):
    monkeypatch.setenv("HELM_RUNTIME_COMMAND", "helmdev")

    assert _runtime_command() == ("helmdev", "-t", "file,terminal")


def test_runtime_command_env_override_still_takes_precedence(monkeypatch):
    monkeypatch.setenv("HELM_RUNTIME_COMMAND", "custom-agent -z")

    assert _runtime_command() == ("custom-agent", "-z")


def test_runtime_bridge_dispatches_input_path_launcher_to_runtime_command(tmp_path):
    fake_runtime = tmp_path / "capture_runtime_input.py"
    captured_prompt = tmp_path / "captured_prompt.md"
    captured_input = tmp_path / "captured_input.md"
    fake_runtime.write_text(
        "import os, pathlib, sys\n"
        f"pathlib.Path({str(captured_prompt)!r}).write_text(sys.argv[1], encoding='utf-8')\n"
        f"pathlib.Path({str(captured_input)!r}).write_text(pathlib.Path(os.environ['HELM_INPUT_PATH']).read_text(encoding='utf-8'), encoding='utf-8')\n"
        "print('captured runtime launcher')\n",
        encoding="utf-8",
    )
    client, workspace_root = make_client(tmp_path, runtime_command=[sys.executable, str(fake_runtime)])
    (workspace_root / "app").mkdir()
    (workspace_root / "app" / "main.py").write_text(
        "def migrate_runtime_bridge():\n"
        "    return 'UNIQUE_DISPATCH_RETRIEVED_CHUNK'\n",
        encoding="utf-8",
    )
    chat_id = client.get("/api/state").json()["projects"][0]["chats"][0]["id"]
    run = client.post(f"/api/chats/{chat_id}/runs", json={"mode": "sideproject", "prompt": "Migrate Helm runtime"}).json()

    started = client.post(f"/api/runs/{run['id']}/runtime/start", json={"timeout_seconds": 10, "confirmed_external_runtime": True})

    assert started.status_code == 202
    wait_for_run_status(client, run["id"], "review")
    launcher_prompt = captured_prompt.read_text(encoding="utf-8")
    dispatched_input = captured_input.read_text(encoding="utf-8")
    assert "read the complete Helm runtime input" in launcher_prompt
    assert "HELM_INPUT_PATH" in launcher_prompt
    assert "context navigation maps" in launcher_prompt
    assert "hybrid retrieved source chunks" in launcher_prompt
    assert "HELM_SYSTEM_MAP" in launcher_prompt
    assert "file/API/UI indexes" in launcher_prompt
    assert "input.md" in launcher_prompt
    assert "HELM_RUNTIME_EVENTS_JSONL" in launcher_prompt
    assert "never raw chain-of-thought" in launcher_prompt
    assert len(launcher_prompt) < 1200
    assert dispatched_input.startswith("# Input")
    assert "## Context navigation maps" in dispatched_input
    assert "docs/HELM_SYSTEM_MAP.md" in dispatched_input
    assert "## Retrieved relevant chunks" in dispatched_input
    assert "UNIQUE_DISPATCH_RETRIEVED_CHUNK" in dispatched_input
    assert "## Workflow governance" in dispatched_input
    assert "## Runtime contracts" in dispatched_input
    assert "system/policies/environment-routing.md" in dispatched_input
    assert "Prompt:\n\nMigrate Helm runtime" in dispatched_input


def test_runtime_bridge_runs_configured_command_and_writes_output_artifact(tmp_path):
    fake_runtime = tmp_path / "fake_runtime.py"
    fake_runtime.write_text(
        "import os\n"
        "print(f\"Bob runtime saw run {os.environ['HELM_RUN_ID']}\")\n"
        "print(f\"Prompt: {os.environ['HELM_RUN_PROMPT']}\")\n"
        "print(f\"Input exists: {os.path.exists(os.environ['HELM_INPUT_PATH'])}\")\n"
        "print(f\"Run contract exists: {os.path.exists(os.environ['HELM_RUN_CONTRACT_PATH'])}\")\n",
        encoding="utf-8",
    )
    client, _ = make_client(tmp_path, runtime_command=[sys.executable, str(fake_runtime)])
    helm_project = next(project for project in client.get("/api/state").json()["projects"] if project["slug"] == "helm")
    chat_id = helm_project["chats"][0]["id"]
    run = client.post(f"/api/chats/{chat_id}/runs", json={"mode": "sideproject", "prompt": "M7 runtime smoke"}).json()

    started = client.post(
        f"/api/runs/{run['id']}/runtime/start",
        json={"timeout_seconds": 10, "confirmed_external_runtime": True},
    )

    assert started.status_code == 202
    data = started.json()
    assert data["run"]["status"] == "running"
    assert data["runtime"]["background"] is True
    final_run = wait_for_run_status(client, run["id"], "review")
    # M18: a clean run auto-advances past review to final_output
    assert final_run["current_stage"] == "final_output"

    output = client.get(f"/api/runs/{run['id']}/artifacts/output.md")
    assert "Bob runtime saw run" in output.json()["content"]
    assert "Input exists: True" in output.json()["content"]
    assert "Run contract exists: True" in output.json()["content"]
    assert output.status_code == 200
    assert "# Runtime output" in output.json()["content"]
    assert "M7 runtime smoke" in output.json()["content"]

    events = client.get(f"/api/runs/{run['id']}/events").json()["events"]
    event_types = [event["type"] for event in events]
    expected_sequence = ["runtime_started", "stage_started", "runtime_completed", "stage_started"]
    start = event_types.index("runtime_started")
    assert event_types[start : start + len(expected_sequence)] == expected_sequence
    # auto-summary (M15a) fires after the review stage starts
    assert "run_summary_generated" in event_types
    completed_payload = json.loads(next(e for e in events if e["type"] == "runtime_completed")["payload_json"])
    assert completed_payload["exit_code"] == 0


def test_runtime_bridge_ingests_real_tool_activity_events(tmp_path):
    fake_runtime = tmp_path / "event_runtime.py"
    fake_runtime.write_text(
        "import json, os\n"
        "path = os.environ['HELM_RUNTIME_EVENTS_JSONL']\n"
        "with open(path, 'a', encoding='utf-8') as f:\n"
        "    f.write(json.dumps({'type': 'thought_summary', 'payload': {'message': 'Planning next safe local step'}}) + '\\n')\n"
        "    f.write(json.dumps({'type': 'tool_activity', 'payload': {'name': 'read_file', 'path': 'system/policies/dox-lite.md', 'status': 'ok'}}) + '\\n')\n"
        "print('Runtime with events done.')\n",
        encoding="utf-8",
    )
    client, _ = make_client(tmp_path, runtime_command=[sys.executable, str(fake_runtime)])
    chat_id = client.get("/api/state").json()["projects"][0]["chats"][0]["id"]
    run = client.post(f"/api/chats/{chat_id}/runs", json={"mode": "sideproject", "prompt": "emit console events"}).json()

    started = client.post(f"/api/runs/{run['id']}/runtime/start", json={"timeout_seconds": 10, "confirmed_external_runtime": True})

    assert started.status_code == 202
    wait_for_run_status(client, run["id"], "review")
    events = client.get(f"/api/runs/{run['id']}/events").json()["events"]
    duplicate_check = client.get(f"/api/runs/{run['id']}/events").json()["events"]
    assert len(duplicate_check) == len(events)
    payloads = {event["type"]: json.loads(event["payload_json"]) for event in events}
    assert payloads["thought_summary"]["message"] == "Planning next safe local step"
    assert payloads["tool_activity"]["name"] == "read_file"
    assert payloads["tool_activity"]["path"] == "system/policies/dox-lite.md"
    audit_log = client.get(f"/api/runs/{run['id']}/artifacts/events.jsonl").json()["content"]
    assert "tool_activity" in audit_log


def test_runtime_bridge_appends_plain_assistant_message_to_chat(tmp_path):
    fake_runtime = tmp_path / "plain_runtime.py"
    fake_runtime.write_text("print('Ahoj Filip, toto je plain odpoveď.')\n", encoding="utf-8")
    client, _ = make_client(tmp_path, runtime_command=[sys.executable, str(fake_runtime)])
    chat_id = client.get("/api/state").json()["projects"][0]["chats"][0]["id"]
    user_message = client.post(f"/api/chats/{chat_id}/messages", json={"role": "user", "content": "ahoj"})
    assert user_message.status_code == 201
    run = client.post(f"/api/chats/{chat_id}/runs", json={"mode": "work", "prompt": "ahoj"}).json()

    started = client.post(
        f"/api/runs/{run['id']}/runtime/start",
        json={"timeout_seconds": 10, "confirmed_external_runtime": True},
    )

    assert started.status_code == 202
    wait_for_run_status(client, run["id"], "review")
    messages = client.get(f"/api/chats/{chat_id}/messages").json()["messages"]
    assert [(message["role"], message["content"]) for message in messages] == [
        ("user", "ahoj"),
        ("assistant", "Ahoj Filip, toto je plain odpoveď."),
    ]


def test_runtime_bridge_does_not_append_duplicate_assistant_message_on_second_start(tmp_path):
    fake_runtime = tmp_path / "plain_runtime.py"
    fake_runtime.write_text("import time\ntime.sleep(0.4)\nprint('Jedna odpoveď.')\n", encoding="utf-8")
    client, _ = make_client(tmp_path, runtime_command=[sys.executable, str(fake_runtime)])
    chat_id = client.get("/api/state").json()["projects"][0]["chats"][0]["id"]
    client.post(f"/api/chats/{chat_id}/messages", json={"role": "user", "content": "ahoj"})
    run = client.post(f"/api/chats/{chat_id}/runs", json={"mode": "work", "prompt": "ahoj"}).json()
    first = client.post(
        f"/api/runs/{run['id']}/runtime/start",
        json={"timeout_seconds": 10, "confirmed_external_runtime": True},
    )
    assert first.status_code == 202

    second = client.post(
        f"/api/runs/{run['id']}/runtime/start",
        json={"timeout_seconds": 10, "confirmed_external_runtime": True},
    )

    assert second.status_code == 409
    wait_for_run_status(client, run["id"], "review")
    messages = client.get(f"/api/chats/{chat_id}/messages").json()["messages"]
    assert [message["role"] for message in messages] == ["user", "assistant"]


def test_runtime_bridge_records_failure_and_keeps_audit_log(tmp_path):
    failing_runtime = tmp_path / "failing_runtime.py"
    failing_runtime.write_text("import sys\nprint('boom before exit')\nsys.exit(7)\n", encoding="utf-8")
    client, _ = make_client(tmp_path, runtime_command=[sys.executable, str(failing_runtime)])
    chat_id = client.get("/api/state").json()["projects"][0]["chats"][0]["id"]
    run = client.post(f"/api/chats/{chat_id}/runs", json={"mode": "work", "prompt": "fail runtime"}).json()

    started = client.post(
        f"/api/runs/{run['id']}/runtime/start",
        json={"timeout_seconds": 10, "confirmed_external_runtime": True},
    )

    assert started.status_code == 202
    data = started.json()
    assert data["run"]["status"] == "running"
    final_run = wait_for_run_status(client, run["id"], "failed")
    assert final_run["current_stage"] == "execute"
    assert "Runtime bridge failed" in final_run["error"]

    output = client.get(f"/api/runs/{run['id']}/artifacts/output.md").json()["content"]
    assert "boom before exit" in output

    audit_log = client.get(f"/api/runs/{run['id']}/artifacts/events.jsonl").json()["content"]
    assert "runtime_started" in audit_log
    assert "runtime_failed" in audit_log

def test_token_refresh_status_default_not_waiting(tmp_path):
    client, _ = make_client(tmp_path)
    helm = _any_project(client)
    chat_id = helm["chats"][0]["id"]
    run = client.post(f"/api/chats/{chat_id}/runs", json={"mode": "work", "prompt": "token status"}).json()
    resp = client.get(f"/api/runs/{run['id']}/token-refresh")
    assert resp.status_code == 200
    data = resp.json()
    assert data["waiting_for_tokens"] is False
    assert data["token_refresh_at"] is None
    assert data["seconds_remaining"] == 0


def test_is_token_exhaustion_error_detects_patterns():
    from app.main import _is_token_exhaustion_error
    assert _is_token_exhaustion_error({"exit_code": 1, "stderr": "Error: rate_limit exceeded", "stdout": ""}) is True
    assert _is_token_exhaustion_error({"exit_code": 1, "stderr": "", "stdout": "HTTP 429 Too Many Requests"}) is True
    assert _is_token_exhaustion_error({"exit_code": 1, "stderr": "context_length_exceeded", "stdout": ""}) is True
    assert _is_token_exhaustion_error({"exit_code": 0, "stderr": "rate_limit", "stdout": ""}) is False
    assert _is_token_exhaustion_error({"exit_code": 1, "stderr": "SyntaxError", "stdout": ""}) is False


