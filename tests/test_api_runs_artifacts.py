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

def test_start_run_creates_initial_events_and_artifacts(tmp_path):
    client, workspace_root = make_client(tmp_path)
    chat_id = client.get("/api/state").json()["projects"][0]["chats"][0]["id"]

    response = client.post(f"/api/chats/{chat_id}/runs", json={"mode": "work", "prompt": "run diagnostics"})

    assert response.status_code == 201
    run = response.json()
    assert run["status"] == "queued"
    assert run["mode"] == "sideproject"
    assert run["artifact_path"].startswith(str(workspace_root / "runs"))

    events = client.get(f"/api/runs/{run['id']}/events")
    assert events.status_code == 200
    event_rows = events.json()["events"]
    event_types = [event["type"] for event in event_rows]
    assert event_types[:3] == ["run_created", "safety_note", "artifacts_initialized"]
    assert "run_contract_initialized" in event_types
    assert "workflow_policy_loaded" in event_types
    assert event_types[-1] == "stage_started"
    payloads = {event["type"]: json.loads(event["payload_json"]) for event in event_rows}
    assert payloads["run_created"]["mode"] == "sideproject"
    assert "Externé akcie" in payloads["safety_note"]["message"]
    assert payloads["artifacts_initialized"]["artifact_path"].startswith(str(workspace_root / "runs"))
    assert payloads["run_contract_initialized"]["artifact"] == "run-contract.md"

    artifacts = client.get(f"/api/runs/{run['id']}/artifacts")
    assert artifacts.status_code == 200
    artifact_names = {item["name"] for item in artifacts.json()["artifacts"]}
    assert {"input.md", "run-contract.md", "plan.md", "output.md", "review.md", "events.jsonl"}.issubset(artifact_names)


def test_run_creation_loads_workflow_governance_into_input_contract_and_events(tmp_path):
    client, workspace_root = make_client(tmp_path)
    docs = workspace_root / "docs"
    docs.mkdir()
    (docs / "HELM_SYSTEM_MAP.md").write_text("# HELM_SYSTEM_MAP\n\nUnique source routing beacon.", encoding="utf-8")
    (docs / "HELM_CONTEXT.md").write_text("# HELM_CONTEXT\n\nUnique Helm architecture beacon.", encoding="utf-8")
    (docs / "FILE_INDEX.md").write_text("# FILE_INDEX\n\nUnique file navigation beacon.", encoding="utf-8")
    (docs / "API_INDEX.md").write_text("# API_INDEX\n\nUnique API endpoint beacon.", encoding="utf-8")
    (docs / "UI_INDEX.md").write_text("# UI_INDEX\n\nUnique UI symbol beacon.", encoding="utf-8")
    (docs / "TOKEN_USAGE_OPTIMIZATION.md").write_text("# TOKEN_USAGE_OPTIMIZATION\n\nUnique chunking discipline beacon.", encoding="utf-8")
    chat_id = client.get("/api/state").json()["projects"][0]["chats"][0]["id"]

    run = client.post(f"/api/chats/{chat_id}/runs", json={"mode": "sideproject", "prompt": "build reliability layer", "context_tier": "L"}).json()

    input_md = client.get(f"/api/runs/{run['id']}/artifacts/input.md").json()["content"]
    assert "## Workflow governance" in input_md
    assert "system/policies/run-contract.md" in input_md
    assert "system/policies/milestone-context-reset.md" in input_md
    assert "system/policies/autonomy-lanes.md" in input_md
    assert "system/policies/knowledge-routing.md" in input_md
    assert "system/policies/ui-architecture.md" in input_md
    assert "system/policies/environment-routing.md" in input_md
    assert "system/failure-patterns.md" in input_md
    assert "Green lane" in input_md
    assert "Memory ukladaj iba pre stabilné fakty" in input_md
    assert "Center workspace panel contains the user-facing text chat" in input_md
    assert "Right Agent Console is for agent observability" in input_md
    assert "Do not duplicate the text chat inside Agent Console" in input_md
    assert "Helm Live is the stable user-facing environment" in input_md
    assert "Any task that modifies Helm/Bob code" in input_md
    assert "## Context navigation maps" in input_md
    assert "Use these project maps before broad source inspection" in input_md
    assert "docs/HELM_SYSTEM_MAP.md" in input_md
    assert "docs/HELM_CONTEXT.md" in input_md
    assert "docs/FILE_INDEX.md" in input_md
    assert "docs/API_INDEX.md" in input_md
    assert "docs/UI_INDEX.md" in input_md
    assert "docs/TOKEN_USAGE_OPTIMIZATION.md" in input_md
    assert "read only targeted chunks instead of full large files" in input_md
    assert "Unique source routing beacon" in input_md
    assert "Unique Helm architecture beacon" in input_md
    assert "Unique file navigation beacon" in input_md
    assert "Unique API endpoint beacon" in input_md
    assert "Unique UI symbol beacon" in input_md
    assert "Unique chunking discipline beacon" in input_md

    run_contract = client.get(f"/api/runs/{run['id']}/artifacts/run-contract.md").json()["content"]
    assert "# Run Contract" in run_contract
    assert "## Goal" in run_contract
    assert "build reliability layer" in run_contract
    assert "## Autonomy Lane" in run_contract
    assert "## Persistence Routing" in run_contract
    assert "## Next Milestone Link" in run_contract

    events = client.get(f"/api/runs/{run['id']}/events").json()["events"]
    event_types = [event["type"] for event in events]
    assert "run_contract_initialized" in event_types
    assert "context_map_loaded" in event_types
    workflow_payloads = [json.loads(event["payload_json"]) for event in events if event["type"] == "workflow_policy_loaded"]
    map_payloads = [json.loads(event["payload_json"]) for event in events if event["type"] == "context_map_loaded"]
    assert {payload["path"] for payload in map_payloads} >= {
        "docs/HELM_SYSTEM_MAP.md",
        "docs/HELM_CONTEXT.md",
        "docs/FILE_INDEX.md",
        "docs/API_INDEX.md",
        "docs/UI_INDEX.md",
        "docs/TOKEN_USAGE_OPTIMIZATION.md",
    }
    assert {payload["source"] for payload in map_payloads} == {"workspace"}
    input_section_order = [input_md.index(f"### {path}") for path in PROJECT_MAP_DOC_PATHS]
    assert input_section_order == sorted(input_section_order)
    assert [payload["path"] for payload in map_payloads] == PROJECT_MAP_DOC_PATHS
    assert all(payload["source_path"].startswith(str(workspace_root / "docs")) for payload in map_payloads)
    assert all(payload["truncated"] is False for payload in map_payloads)
    assert {payload["path"] for payload in workflow_payloads} >= {
        "system/policies/run-contract.md",
        "system/policies/milestone-context-reset.md",
        "system/policies/autonomy-lanes.md",
        "system/policies/knowledge-routing.md",
        "system/policies/ui-architecture.md",
        "system/policies/environment-routing.md",
        "system/failure-patterns.md",
    }

    update = client.put(f"/api/runs/{run['id']}/artifacts/run-contract.md", json={"content": run_contract + "\n## Reviewer\nRequired.\n"})
    assert update.status_code == 200
    versions = client.get(f"/api/runs/{run['id']}/artifact-versions/run-contract.md")
    assert versions.status_code == 200
    assert versions.json()["versions"]

    audit_events = [json.loads(line)["type"] for line in client.get(f"/api/runs/{run['id']}/artifacts/events.jsonl").json()["content"].splitlines()]
    assert audit_events.count("run_contract_initialized") == 1


def test_run_creation_injects_hybrid_retrieved_chunks_and_events(tmp_path):
    client, workspace_root = make_client(tmp_path)
    (workspace_root / "app").mkdir()
    (workspace_root / "shared-ui").mkdir()
    (workspace_root / "tests").mkdir()
    (workspace_root / "app" / "main.py").write_text(
        "def unrelated():\n    return 'ignore me'\n\n"
        "def runtime_event_polling_bridge():\n"
        "    agent_console_runtime_event_polling = 'UNIQUE_BACKEND_RUNTIME_EVENT_BEACON'\n"
        "    return agent_console_runtime_event_polling\n",
        encoding="utf-8",
    )
    (workspace_root / "shared-ui" / "ui").mkdir(parents=True)
    (workspace_root / "shared-ui" / "ui" / "console.js").write_text(
        "function renderRunEvents(events) {\n"
        "  const agentConsolePolling = 'UNIQUE_UI_AGENT_CONSOLE_BEACON';\n"
        "  return events.map((event) => agentConsolePolling + event.type);\n"
        "}\n",
        encoding="utf-8",
    )
    (workspace_root / "tests" / "test_api.py").write_text(
        "def test_runtime_event_polling_regression():\n"
        "    assert 'UNIQUE_TEST_POLLING_BEACON'\n",
        encoding="utf-8",
    )
    chat_id = client.get("/api/state").json()["projects"][0]["chats"][0]["id"]

    run = client.post(
        f"/api/chats/{chat_id}/runs",
        json={"mode": "sideproject", "prompt": "fix Agent Console runtime event polling regression"},
    ).json()

    input_md = client.get(f"/api/runs/{run['id']}/artifacts/input.md").json()["content"]
    assert "## Retrieved relevant chunks" in input_md
    assert "Hybrid local retriever output" in input_md
    assert "UNIQUE_BACKEND_RUNTIME_EVENT_BEACON" in input_md
    assert "UNIQUE_UI_AGENT_CONSOLE_BEACON" in input_md
    assert "UNIQUE_TEST_POLLING_BEACON" in input_md
    assert "def unrelated" not in input_md
    events = client.get(f"/api/runs/{run['id']}/events").json()["events"]
    retrieved_payloads = [json.loads(event["payload_json"]) for event in events if event["type"] == "retrieved_context_chunk"]
    # 2026-12-28: retrieval serves ui/*.js sources, never the generated bundle
    assert {payload["path"] for payload in retrieved_payloads} >= {"app/main.py", "shared-ui/ui/console.js", "tests/test_api.py"}
    assert all(payload["score"] > 0 for payload in retrieved_payloads)
    assert all("start_line" in payload and "end_line" in payload for payload in retrieved_payloads)


def test_hybrid_retrieval_allows_helm_live_root_fallback(tmp_path, monkeypatch):
    fallback_root = tmp_path / "repo"
    (fallback_root / "app").mkdir(parents=True)
    (fallback_root / "app" / "main.py").write_text(
        "def runtime_event_polling_bridge():\n"
        "    agent_console_runtime_event_polling = 'LIVE_ROOT_FALLBACK_BEACON'\n"
        "    return agent_console_runtime_event_polling\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("HELM_PROJECT_DOCS_ROOT", str(fallback_root))
    monkeypatch.delenv("HELM_WORKSPACE_ROOT", raising=False)

    chunks = load_retrieved_context_chunks(
        str(Path.home() / "helm-runtime" / "workspace-live"),
        "fix Agent Console runtime event polling regression",
    )

    assert chunks
    assert chunks[0]["source_path"] == str(fallback_root / "app" / "main.py")
    assert "LIVE_ROOT_FALLBACK_BEACON" in str(chunks[0]["content"])


def test_retrieved_context_uses_safe_markdown_fences_for_embedded_code_blocks():
    rendered = render_retrieved_context([
        {
            "path": "docs/HELM_SYSTEM_MAP.md",
            "source_path": "/tmp/HELM_SYSTEM_MAP.md",
            "start_line": 1,
            "end_line": 5,
            "score": 9,
            "content": "# Example\n```bash\npytest -q\n```",
        }
    ])

    assert "````\n# Example\n```bash\npytest -q\n```\n````" in rendered


def test_run_creation_truncates_large_context_map_doc_in_input_and_events(tmp_path):
    client, workspace_root = make_client(tmp_path)
    docs = workspace_root / "docs"
    docs.mkdir()
    large_ui_index = "# UI_INDEX\n\n" + ("A" * 2600) + "TAIL_SHOULD_NOT_APPEAR"
    (docs / "UI_INDEX.md").write_text(large_ui_index, encoding="utf-8")
    chat_id = client.get("/api/state").json()["projects"][0]["chats"][0]["id"]

    run = client.post(f"/api/chats/{chat_id}/runs", json={"mode": "sideproject", "prompt": "truncate map", "context_tier": "L"}).json()

    input_md = client.get(f"/api/runs/{run['id']}/artifacts/input.md").json()["content"]
    assert "docs/UI_INDEX.md" in input_md
    assert "[truncated — read targeted chunks from this file when needed]" in input_md
    assert "TAIL_SHOULD_NOT_APPEAR" not in input_md
    events = client.get(f"/api/runs/{run['id']}/events").json()["events"]
    map_payloads = [json.loads(event["payload_json"]) for event in events if event["type"] == "context_map_loaded"]
    ui_payload = next(payload for payload in map_payloads if payload["path"] == "docs/UI_INDEX.md")
    assert ui_payload["truncated"] is True
    assert ui_payload["original_size"] == len(large_ui_index)
    assert ui_payload["size"] < ui_payload["original_size"]


def test_run_creation_truncates_large_workflow_policy_in_input(tmp_path):
    client, workspace_root = make_client(tmp_path)
    large_policy = workspace_root / "system" / "policies" / "knowledge-routing.md"
    large_policy.write_text("# Knowledge Routing\n\n" + ("A" * 5000), encoding="utf-8")
    chat_id = client.get("/api/state").json()["projects"][0]["chats"][0]["id"]

    run = client.post(f"/api/chats/{chat_id}/runs", json={"mode": "sideproject", "prompt": "truncate policy", "context_tier": "L"}).json()

    input_md = client.get(f"/api/runs/{run['id']}/artifacts/input.md").json()["content"]
    assert "system/policies/knowledge-routing.md" in input_md
    assert "[truncated]" in input_md


def test_run_creation_loads_runtime_contracts_into_input_and_events(tmp_path, monkeypatch):
    contracts = tmp_path / "contracts"
    contracts.mkdir()
    soul = contracts / "SOUL.md"
    handoff = contracts / "session-health-and-handoff.md"
    dox = contracts / "AGENTS.md"
    soul.write_text("# Bob SOUL\n\nStart every reply with Filip,.\n", encoding="utf-8")
    handoff.write_text("# Session health\n\nAfter 2 compressions create a handoff.\n", encoding="utf-8")
    dox.write_text("# DOX-lite\n\nKeep contracts concise and operational.\n", encoding="utf-8")
    monkeypatch.setenv("HELM_RUNTIME_CONTRACT_PATHS", os.pathsep.join(str(path) for path in [soul, handoff, dox]))
    client, _ = make_client(tmp_path)
    chat_id = client.get("/api/state").json()["projects"][0]["chats"][0]["id"]

    run = client.post(f"/api/chats/{chat_id}/runs", json={"mode": "sideproject", "prompt": "follow contracts"}).json()

    input_md = client.get(f"/api/runs/{run['id']}/artifacts/input.md").json()["content"]
    assert "## Runtime contracts" in input_md
    assert "Start every reply with Filip," in input_md
    assert "After 2 compressions create a handoff" in input_md
    assert "Keep contracts concise and operational" in input_md
    events = client.get(f"/api/runs/{run['id']}/events").json()["events"]
    loaded = [json.loads(event["payload_json"]) for event in events if event["type"] == "runtime_contract_loaded"]
    assert [Path(event["path"]).name for event in loaded] == ["SOUL.md", "session-health-and-handoff.md", "AGENTS.md"]


def test_latest_run_endpoint_returns_null_then_latest_run(tmp_path):
    client, _ = make_client(tmp_path)
    chat_id = client.get("/api/state").json()["projects"][0]["chats"][0]["id"]

    empty = client.get(f"/api/chats/{chat_id}/runs/latest")
    assert empty.status_code == 200
    assert empty.json() == {"run": None}

    first = client.post(f"/api/chats/{chat_id}/runs", json={"mode": "work", "prompt": "first"}).json()
    second = client.post(f"/api/chats/{chat_id}/runs", json={"mode": "work", "prompt": "second"}).json()

    latest = client.get(f"/api/chats/{chat_id}/runs/latest")
    assert latest.status_code == 200
    assert latest.json()["run"]["id"] == second["id"]
    assert latest.json()["run"]["id"] != first["id"]
    assert latest.json()["run"]["prompt"] == "second"


def test_message_then_run_creation_path_for_chat(tmp_path):
    client, _ = make_client(tmp_path)
    chat_id = client.get("/api/state").json()["projects"][0]["chats"][0]["id"]

    message = client.post(f"/api/chats/{chat_id}/messages", json={"role": "user", "content": "Navrhni ďalší krok"})
    assert message.status_code == 201

    run = client.post(f"/api/chats/{chat_id}/runs", json={"mode": "work", "prompt": message.json()["content"]})
    assert run.status_code == 201
    assert run.json()["prompt"] == "Navrhni ďalší krok"

    messages = client.get(f"/api/chats/{chat_id}/messages").json()["messages"]
    latest = client.get(f"/api/chats/{chat_id}/runs/latest").json()["run"]
    assert messages[-1]["content"] == "Navrhni ďalší krok"
    assert latest["id"] == run.json()["id"]


def test_can_read_and_update_run_artifact(tmp_path):
    client, _ = make_client(tmp_path)
    chat_id = client.get("/api/state").json()["projects"][0]["chats"][0]["id"]
    run = client.post(f"/api/chats/{chat_id}/runs", json={"mode": "work", "prompt": "run diagnostics"}).json()

    read_before = client.get(f"/api/runs/{run['id']}/artifacts/input.md")
    assert read_before.status_code == 200
    assert "run diagnostics" in read_before.json()["content"]

    updated = client.put(
        f"/api/runs/{run['id']}/artifacts/review.md",
        json={"content": "# Review\n\nSchválené."},
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "review.md"

    read_after = client.get(f"/api/runs/{run['id']}/artifacts/review.md")
    assert read_after.json()["content"] == "# Review\n\nSchválené."


def test_artifact_updates_create_readable_versions(tmp_path):
    client, _ = make_client(tmp_path)
    chat_id = client.get("/api/state").json()["projects"][0]["chats"][0]["id"]
    run = client.post(f"/api/chats/{chat_id}/runs", json={"mode": "work", "prompt": "version backups"}).json()

    original = client.get(f"/api/runs/{run['id']}/artifacts/plan.md").json()["content"]

    first = client.put(f"/api/runs/{run['id']}/artifacts/plan.md", json={"content": "# Plan\n\nFirst edit."})
    assert first.status_code == 200
    first_saved = first.json()["version_saved"]
    assert first_saved["artifact"] == "plan.md"
    assert first_saved["path"].startswith(".versions/plan.md/")

    versions_after_first = client.get(f"/api/runs/{run['id']}/artifact-versions/plan.md")
    assert versions_after_first.status_code == 200
    versions = versions_after_first.json()["versions"]
    assert [version["id"] for version in versions] == [first_saved["id"]]

    original_version = client.get(f"/api/runs/{run['id']}/artifact-versions/plan.md", params={"version": first_saved["id"]})
    assert original_version.status_code == 200
    assert original_version.json()["content"] == original

    second = client.put(f"/api/runs/{run['id']}/artifacts/plan.md", json={"content": "# Plan\n\nSecond edit."})
    assert second.status_code == 200
    second_saved = second.json()["version_saved"]
    assert second_saved["id"] != first_saved["id"]

    versions_after_second = client.get(f"/api/runs/{run['id']}/artifact-versions/plan.md").json()["versions"]
    assert [version["id"] for version in versions_after_second] == [first_saved["id"], second_saved["id"]]

    previous_version = client.get(f"/api/runs/{run['id']}/artifact-versions/plan.md", params={"version": second_saved["id"]})
    assert previous_version.status_code == 200
    assert previous_version.json()["content"] == "# Plan\n\nFirst edit."


def test_version_files_are_hidden_from_normal_artifact_list(tmp_path):
    client, _ = make_client(tmp_path)
    chat_id = client.get("/api/state").json()["projects"][0]["chats"][0]["id"]
    run = client.post(f"/api/chats/{chat_id}/runs", json={"mode": "work", "prompt": "hidden versions"}).json()

    updated = client.put(f"/api/runs/{run['id']}/artifacts/review.md", json={"content": "# Review\n\nEdited."})
    assert updated.status_code == 200

    artifacts = client.get(f"/api/runs/{run['id']}/artifacts")
    assert artifacts.status_code == 200
    names = {item["name"] for item in artifacts.json()["artifacts"]}
    assert ".versions" not in names
    assert not any(".versions" in name for name in names)


def test_events_jsonl_is_readable_but_not_writable(tmp_path):
    client, _ = make_client(tmp_path)
    chat_id = client.get("/api/state").json()["projects"][0]["chats"][0]["id"]
    run = client.post(f"/api/chats/{chat_id}/runs", json={"mode": "work", "prompt": "run diagnostics"}).json()

    read_events = client.get(f"/api/runs/{run['id']}/artifacts/events.jsonl")
    assert read_events.status_code == 200
    original_content = read_events.json()["content"]
    assert "artifacts_initialized" in original_content

    blocked = client.put(
        f"/api/runs/{run['id']}/artifacts/events.jsonl",
        json={"content": "corrupt audit log"},
    )
    assert blocked.status_code == 403

    read_after = client.get(f"/api/runs/{run['id']}/artifacts/events.jsonl")
    assert read_after.json()["content"] == original_content

    versions = client.get(f"/api/runs/{run['id']}/artifact-versions/events.jsonl")
    assert versions.status_code == 403


def test_put_artifact_path_traversal_is_blocked(tmp_path):
    client, _ = make_client(tmp_path)
    chat_id = client.get("/api/state").json()["projects"][0]["chats"][0]["id"]
    run = client.post(f"/api/chats/{chat_id}/runs", json={"mode": "work", "prompt": "run diagnostics"}).json()

    response = client.put(f"/api/runs/{run['id']}/artifacts/../review.md", json={"content": "bad"})

    assert response.status_code in {400, 403, 404}


def test_review_gate_endpoints_record_events_and_status(tmp_path):
    client, _ = make_client(tmp_path)
    chat_id = client.get("/api/state").json()["projects"][0]["chats"][0]["id"]
    run = client.post(f"/api/chats/{chat_id}/runs", json={"mode": "work", "prompt": "run diagnostics"}).json()

    approved = client.post(f"/api/runs/{run['id']}/approve", json={"note": "pokračuj"})
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"
    latest_after_approve = client.get(f"/api/chats/{chat_id}/runs/latest")
    assert latest_after_approve.status_code == 200
    assert latest_after_approve.json()["run"]["id"] == run["id"]
    assert latest_after_approve.json()["run"]["status"] == "approved"

    rerun = client.post(f"/api/runs/{run['id']}/rerun-stage", json={"stage": "plan", "reason": "uprav scope"})
    assert rerun.status_code == 200
    assert rerun.json()["status"] == "queued"
    latest_after_rerun = client.get(f"/api/chats/{chat_id}/runs/latest")
    assert latest_after_rerun.status_code == 200
    assert latest_after_rerun.json()["run"]["id"] == run["id"]
    assert latest_after_rerun.json()["run"]["status"] == "queued"

    events = client.get(f"/api/runs/{run['id']}/events").json()["events"]
    assert [event["type"] for event in events][-2:] == ["approved", "rerun_stage_requested"]


def test_artifact_path_traversal_is_blocked(tmp_path):
    client, _ = make_client(tmp_path)
    chat_id = client.get("/api/state").json()["projects"][0]["chats"][0]["id"]
    run = client.post(f"/api/chats/{chat_id}/runs", json={"mode": "work", "prompt": "run diagnostics"}).json()

    response = client.get(f"/api/runs/{run['id']}/artifacts/../secret.txt")

    assert response.status_code in {400, 404}


def test_tutor_policy_endpoint_is_removed(tmp_path):
    client, _ = make_client(tmp_path)

    response = client.post("/api/tutor/classify", json={"text": "Sprav mi hotovú prezentáciu z dejepisu"})

    assert response.status_code == 404


def test_shared_ui_does_not_expose_learning_tutor_gate(tmp_path):
    client, _ = make_client(tmp_path)

    response = client.get("/")

    assert response.status_code == 200
    html = response.text
    assert "data-tutor-boundary" not in html
    assert "/api/tutor/classify" not in html
    assert "Tutor AI boundary" not in html


def test_learning_run_no_longer_blocks_finished_schoolwork(tmp_path):
    client, _ = make_client(tmp_path)
    project = client.post("/api/projects", json={"name": "Dejepis", "mode_default": "learning"}).json()
    state = client.get("/api/state", params={"mode": "learning"}).json()
    chat_id = next(row for row in state["projects"] if row["id"] == project["id"])["chats"][0]["id"]

    response = client.post(f"/api/chats/{chat_id}/runs", json={"mode": "learning", "prompt": "Sprav mi hotovú prezentáciu z dejepisu"})

    assert response.status_code == 201
    run = response.json()
    assert run["mode"] == "learning"
    latest = client.get(f"/api/chats/{chat_id}/runs/latest").json()["run"]
    assert latest["id"] == run["id"]


def test_learning_run_does_not_inject_tutor_workflow_contract_or_event(tmp_path):
    client, workspace_root = make_client(tmp_path)
    project = client.post("/api/projects", json={"name": "Matika learning", "mode_default": "learning"}).json()
    state = client.get("/api/state", params={"mode": "learning"}).json()
    chat_id = next(row for row in state["projects"] if row["id"] == project["id"])["chats"][0]["id"]

    response = client.post(f"/api/chats/{chat_id}/runs", json={"mode": "learning", "prompt": "Vysvetli mi kvadratické rovnice a daj mi otázky"})

    assert response.status_code == 201
    run = response.json()
    input_md = client.get(f"/api/runs/{run['id']}/artifacts/input.md").json()["content"]
    assert "## Tutor workflow" not in input_md
    assert "Classification: safe_tutor" not in input_md

    run_contract = client.get(f"/api/runs/{run['id']}/artifacts/run-contract.md").json()["content"]
    assert "## Tutor Workflow" not in run_contract
    assert "Hotový školský výstup" not in run_contract

    events = client.get(f"/api/runs/{run['id']}/events").json()["events"]
    event_types = [event["type"] for event in events]
    assert "tutor_workflow_initialized" not in event_types
    assert (workspace_root / "runs").exists()


def test_client_cannot_bypass_mode_by_posting_learning_mode_to_non_learning_chat(tmp_path):
    client, _ = make_client(tmp_path)
    chat_id = client.get("/api/state").json()["projects"][0]["chats"][0]["id"]

    response = client.post(f"/api/chats/{chat_id}/runs", json={"mode": "learning", "prompt": "Sprav mi hotovú prezentáciu z dejepisu"})

    assert response.status_code == 201
    assert response.json()["mode"] == "sideproject"


