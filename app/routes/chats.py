"""Chat message/run routes. Extracted mechanically from app.main create_app.

No behaviour change: routes, payloads and error details are identical.
Connection access goes through request.app.state.db_path (set by create_app)."""
from __future__ import annotations

import json

from fastapi import APIRouter, HTTPException, Request

from ..db import connect, list_run_summaries_by_project, row_to_dict
from ..git_tools import _git_head_commit
from ..payloads import (
    _read_project_context,
    _settings_payload,
)
from ..runtime_bridge import (
    STAGE_LABELS,
    _record_run_event,
    _start_runtime_bridge_background,
)
from ..schemas import (
    ChatRunCreate,
    MessageCreate,
    RunCreate,
)
from ..source_sandbox import _validate_source_root
from ..workspace import (
    classify_context_tier,
    create_run_artifacts,
    load_project_map_docs,
    load_retrieved_context_chunks,
    load_runtime_contracts,
    load_symbol_index,
    load_workflow_policies,
)
from .projects import _require_chat, _require_project
from pathlib import Path

router = APIRouter()


def _recent_chat_transcript(conn, chat_id: int, prompt: str, limit: int = 7) -> list[dict[str, str]]:
    """Prior turns of this chat, newest-last, excluding the current prompt.

    create_chat_run_loop persists the user message BEFORE creating the run,
    so the just-inserted row would duplicate the prompt — drop it by content.
    """
    rows = list(
        conn.execute(
            "SELECT role, content FROM messages WHERE chat_id = ? ORDER BY id DESC LIMIT ?",
            (chat_id, limit),
        )
    )
    history = [{"role": row["role"], "content": row["content"]} for row in reversed(rows)]
    if history and history[-1]["role"] == "user" and history[-1]["content"] == prompt:
        history.pop()
    return history


def _create_run_for_chat(request: Request, conn, chat_id: int, prompt: str, explicit_permission: bool = False, context_tier: str | None = None) -> dict:
    chat = _require_chat(conn, chat_id)
    project = _require_project(conn, chat["project_id"])
    run_mode = project["mode_default"]
    project_context = _read_project_context(project)
    source_root_raw = str(project.get("source_root") or "").strip()
    source_root_path = (
        _validate_source_root(source_root_raw, request.app.state.allowed_source_roots)
        if source_root_raw
        else None
    )
    base_commit = _git_head_commit(source_root_path) if source_root_raw else _git_head_commit()
    cur = conn.execute(
        "INSERT INTO runs(chat_id, status, mode, prompt, current_stage, stage_status, base_commit) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (chat_id, "queued", run_mode, prompt, "input", "active", base_commit or None),
    )
    run_id = cur.lastrowid
    retrieval_root = source_root_path or request.app.state.workspace_root
    project_map_docs = load_project_map_docs(retrieval_root)
    retrieved_context_chunks = load_retrieved_context_chunks(retrieval_root, prompt)
    symbol_index = load_symbol_index(retrieval_root, prompt)
    workflow_policies = load_workflow_policies(request.app.state.workspace_root)
    runtime_contracts = load_runtime_contracts()
    # M15a -> M17 bridge: auto-generated summaries are fresher than any
    # hand-maintained "current milestone" prose, so feed them as context.
    recent_run_summaries = list_run_summaries_by_project(conn, project["id"], limit=3)
    artifact_dir = create_run_artifacts(
        request.app.state.workspace_root,
        run_id,
        prompt,
        run_mode,
        project_context,
        project_map_docs=project_map_docs,
        retrieved_context_chunks=retrieved_context_chunks,
        symbol_index=symbol_index,
        workflow_policies=workflow_policies,
        runtime_contracts=runtime_contracts,
        context_tier=context_tier,
        recent_run_summaries=recent_run_summaries,
        chat_history=_recent_chat_transcript(conn, chat_id, prompt),
    )
    conn.execute("UPDATE runs SET artifact_path = ? WHERE id = ?", (str(artifact_dir), run_id))
    conn.execute(
        "INSERT INTO run_events(run_id, type, payload_json) VALUES (?, ?, ?)",
        (run_id, "run_created", json.dumps({"mode": run_mode, "project_id": project["id"]}, ensure_ascii=False)),
    )
    safety_enabled = _settings_payload(conn)["safety_policy_enabled"]
    safety_message = (
        "Externé akcie a zápisy sú blokované bez potvrdenia."
        if safety_enabled
        else "Safety policy je vypnutá: runtime môže štartovať bez approval kroku."
    )
    conn.execute(
        "INSERT INTO run_events(run_id, type, payload_json) VALUES (?, ?, ?)",
        (run_id, "safety_note", json.dumps({"message": safety_message, "enabled": safety_enabled}, ensure_ascii=False)),
    )
    conn.execute(
        "INSERT INTO run_events(run_id, type, payload_json) VALUES (?, ?, ?)",
        (run_id, "artifacts_initialized", json.dumps({"artifact_path": str(artifact_dir)}, ensure_ascii=False)),
    )
    # Log the tier decision for every run so thresholds can be tuned from
    # real data later (see GET /api/context/tier-stats).
    tier_decision = classify_context_tier(prompt, override=context_tier)
    _record_run_event(
        conn,
        run_id,
        "context_tier_selected",
        {
            "tier": tier_decision["tier"],
            "budget_tokens": tier_decision["budget_tokens"],
            "override": tier_decision["override"],
            "reason": tier_decision["reason"],
            "signals": tier_decision["signals"],
            "rendered_chars": len((Path(artifact_dir) / "input.md").read_text(encoding="utf-8"))
            if (Path(artifact_dir) / "input.md").exists()
            else 0,
            "summaries_injected": len(recent_run_summaries),
        },
        str(artifact_dir),
    )
    _record_run_event(
        conn,
        run_id,
        "run_contract_initialized",
        {"artifact": "run-contract.md", "mode": run_mode},
        str(artifact_dir),
    )
    for map_doc in project_map_docs:
        _record_run_event(
            conn,
            run_id,
            "context_map_loaded",
            {
                "name": map_doc["name"],
                "path": map_doc["path"],
                "source_path": map_doc["source_path"],
                "source": map_doc["source"],
                "size": len(str(map_doc["content"])),
                "original_size": map_doc["original_size"],
                "truncated": map_doc["truncated"],
            },
            str(artifact_dir),
        )
    if symbol_index:
        # M22: log the decision so the grep-avoidance benefit is measurable
        # later rather than assumed.
        _record_run_event(
            conn,
            run_id,
            "symbol_index_loaded",
            {
                "count": len(symbol_index),
                "symbols": [
                    {"name": hit["name"], "path": hit["path"], "line": hit["line"]}
                    for hit in symbol_index[:12]
                ],
            },
            str(artifact_dir),
        )
    for chunk in retrieved_context_chunks:
        _record_run_event(
            conn,
            run_id,
            "retrieved_context_chunk",
            {
                "path": chunk["path"],
                "source_path": chunk["source_path"],
                "start_line": chunk["start_line"],
                "end_line": chunk["end_line"],
                "score": chunk["score"],
                "truncated": chunk["truncated"],
                "size": len(str(chunk["content"])),
            },
            str(artifact_dir),
        )
    for policy in workflow_policies:
        _record_run_event(
            conn,
            run_id,
            "workflow_policy_loaded",
            {"name": policy["name"], "path": policy["path"], "size": len(policy["content"])},
            str(artifact_dir),
        )
    for contract in runtime_contracts:
        _record_run_event(
            conn,
            run_id,
            "runtime_contract_loaded",
            {"name": contract["name"], "path": contract["path"], "size": len(contract["content"])},
            str(artifact_dir),
        )
    _record_run_event(
        conn,
        run_id,
        "stage_started",
        {"stage": "input", "label": STAGE_LABELS["input"]},
        str(artifact_dir),
    )
    return row_to_dict(conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone())


@router.get("/api/chats/{chat_id}/messages")
def list_messages(chat_id: int, request: Request):
    with connect(request.app.state.db_path) as conn:
        _require_chat(conn, chat_id)
        messages = [
            row_to_dict(row)
            for row in conn.execute("SELECT * FROM messages WHERE chat_id = ? ORDER BY id", (chat_id,))
        ]
    return {"messages": messages}

@router.post("/api/chats/{chat_id}/messages", status_code=201)
def create_message(chat_id: int, body: MessageCreate, request: Request):
    with connect(request.app.state.db_path) as conn:
        _require_chat(conn, chat_id)
        cur = conn.execute(
            "INSERT INTO messages(chat_id, role, content) VALUES (?, ?, ?)",
            (chat_id, body.role, body.content),
        )
        row = conn.execute("SELECT * FROM messages WHERE id = ?", (cur.lastrowid,)).fetchone()
        return row_to_dict(row)

@router.post("/api/chats/{chat_id}/runs", status_code=201)
def create_run(chat_id: int, body: RunCreate, request: Request):
    with connect(request.app.state.db_path) as conn:
        return _create_run_for_chat(request, conn, chat_id, body.prompt, explicit_permission=body.explicit_permission, context_tier=body.context_tier)

@router.post("/api/chats/{chat_id}/run-loop", status_code=201)
def create_chat_run_loop(chat_id: int, body: ChatRunCreate, request: Request):
    with connect(request.app.state.db_path) as conn:
        _require_chat(conn, chat_id)
        cur = conn.execute(
            "INSERT INTO messages(chat_id, role, content) VALUES (?, ?, ?)",
            (chat_id, "user", body.content),
        )
        message = row_to_dict(conn.execute("SELECT * FROM messages WHERE id = ?", (cur.lastrowid,)).fetchone())
        run = _create_run_for_chat(request, conn, chat_id, body.content, explicit_permission=body.explicit_permission, context_tier=body.context_tier)
        response: dict[str, object] = {"message": message, "run": run, "runtime": None}
        if not body.start_runtime:
            return response
        runtime = _start_runtime_bridge_background(
            conn,
            request.app.state.db_path,
            run,
            request.app.state.runtime_command,
            body.timeout_seconds,
            workspace_root=request.app.state.workspace_root,
            allowed_source_roots=request.app.state.allowed_source_roots,
            source_root_sandbox_ready=request.app.state.source_root_sandbox_ready,
            source_root_runtime_command=request.app.state.source_root_runtime_command,
            source_root_profile=request.app.state.source_root_sandbox_profile,
            source_root_image=request.app.state.source_root_sandbox_image,
        )
        updated = row_to_dict(conn.execute("SELECT * FROM runs WHERE id = ?", (run["id"],)).fetchone())
        response.update({"run": updated, "runtime": runtime})
        return response

@router.get("/api/chats/{chat_id}/runs/latest")
def latest_run(chat_id: int, request: Request):
    with connect(request.app.state.db_path) as conn:
        _require_chat(conn, chat_id)
        row = conn.execute("SELECT * FROM runs WHERE chat_id = ? ORDER BY id DESC LIMIT 1", (chat_id,)).fetchone()
        return {"run": row_to_dict(row) if row else None}
