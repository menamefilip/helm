from __future__ import annotations

import json
import logging
import os
import re
import shlex
import sqlite3
import subprocess
import shutil
import threading
import time
import uuid
import asyncio
from pathlib import Path
from collections.abc import Sequence
from datetime import date as dt_date

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

logger = logging.getLogger("helm")

from .db import connect, init_db, row_to_dict
from .db import create_or_update_run_summary, get_run_summary, list_run_summaries_by_project
from .sse import sse_broadcaster
from .source_sandbox import (
    DEFAULT_SOURCE_ROOT_IMAGE,
    SOURCE_ROOT_ARTIFACT_CONTAINER_PATH,
    SOURCE_ROOT_CONTAINER_PATH,
    _source_root_runtime_command,
    _source_root_sandbox_environment,
    _source_root_sandbox_is_ready,
    _validate_run_artifact_root,
    _validate_source_root,
)
from .git_tools import (
    _git_head_commit,
    _repo_diff_payload,
    _run_scoped_changed_files,
    _undo_run_patch,
)
from .payloads import (
    _DAILY_PLAN_ITEM_SELECT,
    _validate_iso_date,
    _EVERYDAY_SELECT,
    _GOAL_SELECT,
    _app_setting,
    _daily_plan_item_to_dict,
    _daily_plan_payload,
    _everyday_item_to_dict,
    _everyday_payload,
    _memory_item_to_dict,
    _project_context_path,
    _project_file_to_dict,
    _project_goal_to_dict,
    _project_workspace_payload,
    _read_project_context,
    _settings_payload,
    _stage_defaults,
    _team_workflow_step_to_dict,
    _team_workflow_to_dict,
    _telegram_inbox_to_dict,
    _telegram_outbox_to_dict,
    _telegram_sync_payload,
    _metadata_dict,
    _reject_null_fields,
    _require_goal_vision,
    _require_project_goal,
    _validate_project_goal_links,
    _validate_project_file_path,
    _set_app_setting,
    _bool_setting,
)
from .context_packet import (
    _cap_context_sections,
    _context_meter_payload,
    _context_packet_payload,
    _daily_context,
    _goals_context,
    _identity_context,
    _memory_context,
    _pinned_files_context,
    _project_context,
    _recent_messages_context,
    _recent_runs_context,
    _render_context_packet,
    _safety_context,
    _section,
    _short,
    _team_context,
)
from .routes.projects import (
    _require_project,
    _require_run_with_artifacts,
    _unique_project_slug,
    _validated_stage,
)
from .routes.runs import (
    _build_run_telegram_report,
    _read_stdout_tail,
    _safe_artifact_path,
    _safe_artifact_version_path,
    _stage_progress,
)
from .runtime_bridge import (
    RUNTIME_EVENT_TYPES,
    TOOL_HARVEST_MAX_ROWS,
    TOOL_SUMMARY_ARG_KEYS,
    TOOL_SUMMARY_REDACT_KEYS,
    _TOOL_HARVEST_LOCK,
    _assess_run_completion,
    _auto_run_summary,
    _execute_runtime_process,
    _extract_test_results,
    _finalize_runtime_bridge,
    _get_token_refresh_seconds,
    _harvest_runtime_tool_events,
    _ingest_runtime_events,
    _is_token_exhaustion_error,
    _matched_token_pattern,
    _plain_assistant_message,
    _python_syntax_check,
    _record_run_event,
    _run_runtime_bridge_worker,
    _runtime_launcher_prompt,
    _runtime_state_db_path,
    _scrub_secrets,
    _seconds_from_now_iso,
    _start_runtime_bridge_background,
    _summarise_runtime_stdout,
    _tool_call_summary,
    _write_runtime_output,
)
from .schemas import (
    ArtifactUpdate,
    ChatCreate,
    ChatRunCreate,
    ContextClassifyRequest,
    DailyPlanItemCreate,
    DailyPlanItemUpdate,
    DailyPlanUpdate,
    EverydayItemCreate,
    EverydayItemUpdate,
    GoalVisionCreate,
    GoalVisionUpdate,
    MemoryItemCreate,
    MemoryItemUpdate,
    MessageCreate,
    ProjectCreate,
    ProjectOpen,
    ProjectContextUpdate,
    ProjectSourceRootUpdate,
    ProjectFileCreate,
    ProjectGoalCreate,
    ProjectGoalUpdate,
    ProjectNoteCreate,
    ProjectStageDefaultUpsert,
    ProjectTaskCreate,
    ProjectTaskUpdate,
    RerunStageRequest,
    RunCreate,
    RunSummaryCreate,
    RunSummaryResponse,
    RunTokenRefreshResponse,
    RuntimeStartRequest,
    SettingsUpdate,
    StageAdvanceRequest,
    TelegramCaptureRequest,
    TelegramInboxCreate,
    TelegramInboxUpdate,
    TelegramOutboxCreate,
    TelegramOutboxUpdate,
    TelegramRunReportCreate,
    TelegramSyncSettingsUpdate,
    TeamWorkflowCreate,
    TeamWorkflowStepCreate,
    TeamWorkflowStepSpawn,
    TeamWorkflowStepUpdate,
    TeamWorkflowTemplateCreate,
)
from .workspace import (
    TIER_SEQUENCE,
    WRITABLE_ARTIFACTS,
    append_event,
    classify_context_tier,
    bootstrap_workspace,
    create_project_workspace,
    create_run_artifacts,
    list_artifact_versions,
    list_artifacts,
    load_project_map_docs,
    load_retrieved_context_chunks,
    load_symbol_index,
    load_runtime_contracts,
    load_workflow_policies,
    resolve_artifact,
    resolve_artifact_version,
    save_artifact_version,
    slugify,
    workspace_tree,
)

DEFAULT_DB = Path(os.getenv("BOB_WORKSPACE_DB", str(Path.home() / "helm-runtime" / "dev" / "data" / "workspace.db")))
DEFAULT_WORKSPACE_ROOT = Path(os.getenv("HELM_WORKSPACE_ROOT", str(Path.home() / "helm-runtime" / "workspace-dev")))
DEFAULT_ALLOWED_SOURCE_ROOTS = (Path.home() / "ObsidianVault" / "helm" / "dev",)
DEFAULT_SOURCE_ROOT_PROFILE = os.getenv("HELM_SOURCE_ROOT_SANDBOX_PROFILE", "helmdev-sandbox")
# UI source root. Overridable so Dev and Live can serve *different* UI files:
# with this hardcoded to the shared UI mirror, both instances served the same app.js,
# which silently defeated the dev/prod split for all UI work (an edit in the dev
# repo either showed up on Live too, or -- once synced -- on neither).
# Direct local runs/tests default to the shared UI mirror; systemd units override it per instance.
SHARED_UI_ROOT = Path(
    os.getenv("HELM_SHARED_UI_ROOT", str(Path.home() / "ObsidianVault" / "helm" / "ui"))
)
# CI / fresh clones: the mirror above does not exist, fall back to the
# in-repo shared-ui/ copy so the app serves HTML instead of a JSON 404.
# Only when HELM_SHARED_UI_ROOT is unset -- an explicit override always wins
# (test_shared_ui_root_env_override_is_honoured pins a bare tmp_path).
if "HELM_SHARED_UI_ROOT" not in os.environ and not (SHARED_UI_ROOT / "index.html").exists():
    _repo_ui = Path(__file__).resolve().parents[1] / "shared-ui"
    if (_repo_ui / "index.html").exists():
        SHARED_UI_ROOT = _repo_ui
# Which instance is this? Dev (8791) and Live (8790) serve a visually identical
# UI, so without this it is easy to act on the wrong one -- exactly the confusion
# that made the missing dev/prod split dangerous. These were already set in both
# systemd units but read by no code, i.e. dead configuration.
HELM_ENV = os.getenv("HELM_ENV", "live")
HELM_ENV_LABEL = os.getenv("HELM_ENV_LABEL", "Helm")
SHARED_UI = SHARED_UI_ROOT / "index.html"
SHARED_UI_STYLES = SHARED_UI_ROOT / "styles.css"
SHARED_UI_SCRIPT = SHARED_UI_ROOT / "app.js"
SHARED_UI_ASSETS = SHARED_UI_ROOT / "assets"
STAGE_SEQUENCE = ["input", "plan", "execute", "review", "final_output"]
STAGE_LABELS = {
    "input": "Input",
    "plan": "Plan",
    "execute": "Execute",
    "review": "Review",
    "final_output": "Final output",
}
DEFAULT_RUNTIME_COMMAND = ("helmdev", "-z")


def _runtime_command(runtime_command: Sequence[str] | str | None = None) -> tuple[str, ...]:
    if runtime_command is None:
        env_command = os.getenv("HELM_RUNTIME_COMMAND", "").strip()
        if env_command:
            command = tuple(shlex.split(env_command))
        else:
            command = DEFAULT_RUNTIME_COMMAND
    elif isinstance(runtime_command, str):
        command = tuple(shlex.split(runtime_command))
    else:
        command = tuple(str(part) for part in runtime_command)

    # Helm's launcher prompt tells the CLI agent to read input.md, and the
    # runtime contract assumes file access plus a terminal for coding work.
    # Keep these tools scoped to Helm invocations instead of enabling them
    # globally in the user's Hermes profile.
    if (
        command
        and Path(command[0]).name in {"helmdev", "hermes"}
        and not any(
            part in {"-t", "--toolsets"}
            or part.startswith("--toolsets=")
            or (part.startswith("-t") and part != "-t")
            for part in command
        )
    ):
        insert_at = command.index("-z") if "-z" in command else len(command)
        command = command[:insert_at] + ("-t", "file,terminal") + command[insert_at:]
    return command


def create_app(
    db_path: str | Path = DEFAULT_DB,
    workspace_root: str | Path = DEFAULT_WORKSPACE_ROOT,
    runtime_command: Sequence[str] | str | None = None,
    allowed_source_roots: Sequence[str | Path] | None = None,
    source_root_runtime_command: Sequence[str] | str | None = None,
    source_root_sandbox_ready: bool | None = None,
) -> FastAPI:
    db_path = Path(db_path)
    workspace_root = bootstrap_workspace(workspace_root)
    init_db(db_path)
    app = FastAPI(title="Helm API", version="0.2.0")
    app.state.db_path = db_path
    app.state.workspace_root = workspace_root
    roots = DEFAULT_ALLOWED_SOURCE_ROOTS if allowed_source_roots is None else allowed_source_roots
    app.state.allowed_source_roots = tuple(Path(root).expanduser().resolve() for root in roots)
    app.state.source_root_sandbox_profile = DEFAULT_SOURCE_ROOT_PROFILE
    app.state.source_root_sandbox_image = DEFAULT_SOURCE_ROOT_IMAGE
    app.state.source_root_sandbox_ready = source_root_sandbox_ready
    if source_root_runtime_command is None:
        app.state.source_root_runtime_command = _source_root_runtime_command(app.state.source_root_sandbox_profile)
    elif isinstance(source_root_runtime_command, str):
        app.state.source_root_runtime_command = tuple(shlex.split(source_root_runtime_command))
    else:
        app.state.source_root_runtime_command = tuple(str(part) for part in source_root_runtime_command)
    app.state.runtime_command = _runtime_command(runtime_command)
    with connect(app.state.db_path) as conn:
        _normalize_project_roots(conn, app.state.workspace_root)
    if SHARED_UI_ASSETS.exists():
        app.mount("/assets", StaticFiles(directory=SHARED_UI_ASSETS), name="assets")

    from .routes.settings import router as settings_router
    app.include_router(settings_router)
    from .routes.workflows import router as workflows_router
    app.include_router(workflows_router)
    from .routes.telegram import router as telegram_router
    app.include_router(telegram_router)
    from .routes.memory import router as memory_router
    app.include_router(memory_router)
    from .routes.everyday import router as everyday_router
    app.include_router(everyday_router)
    from .routes.projects import router as projects_router
    app.include_router(projects_router)
    from .routes.runs import router as runs_router
    app.include_router(runs_router)
    from .routes.goals import router as goals_router
    app.include_router(goals_router)

    def get_conn():
        return connect(app.state.db_path)

    @app.get("/")
    def index():
        if SHARED_UI.exists():
            return FileResponse(SHARED_UI)
        return {"service": "helm-api", "ui": "not_found"}

    @app.get("/styles.css")
    def shared_ui_styles():
        if SHARED_UI_STYLES.exists():
            return FileResponse(SHARED_UI_STYLES, media_type="text/css")
        raise HTTPException(status_code=404, detail="Shared UI stylesheet not found")

    @app.get("/app.js")
    def shared_ui_script():
        if SHARED_UI_SCRIPT.exists():
            return FileResponse(SHARED_UI_SCRIPT, media_type="application/javascript")
        raise HTTPException(status_code=404, detail="Shared UI script not found")


    @app.get("/api/events/stream")
    async def events_stream():
        """Server-Sent Events endpoint for real-time push.

        Clients connect here and receive events:
        - run_completed / run_failed / run_needs_attention
        - new_message (new user message detected)
        - heartbeat (keeps connection alive)
        """
        client_id, queue = sse_broadcaster.register_sync()

        async def event_generator():
            try:
                # Initial hello so client knows connection is live
                hello = json.dumps({"client_id": client_id})
                yield f"event: connected\ndata: {hello}\n\n"
                while True:
                    try:
                        payload = await asyncio.wait_for(queue.get(), timeout=30.0)
                        event = payload.get("event", "message")
                        data = json.dumps(payload.get("data", {}))
                        yield f"event: {event}\ndata: {data}\n\n"
                    except asyncio.TimeoutError:
                        # Keep-alive comment to prevent proxy timeout
                        yield f": heartbeat\n\n"
            except asyncio.CancelledError:
                pass
            finally:
                sse_broadcaster.unregister_sync(client_id)

        return StreamingResponse(
            event_generator(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )

    @app.get("/api/state")
    def state(mode: str | None = None):
        with get_conn() as conn:
            projects = []
            query = "SELECT * FROM projects"
            params: tuple[str, ...] = ()
            if mode:
                if mode not in {"learning", "work", "sideproject"}:
                    raise HTTPException(status_code=400, detail="Invalid mode")
                query += " WHERE mode_default = ?"
                params = (mode,)
            query += " ORDER BY id"
            for project_row in conn.execute(query, params):
                project = row_to_dict(project_row)
                chats = [
                    row_to_dict(row)
                    for row in conn.execute(
                        "SELECT id, title, mode, archived, created_at, updated_at FROM chats WHERE project_id = ? ORDER BY id",
                        (project["id"],),
                    )
                ]
                project["chats"] = chats
                projects.append(project)
        return {
            "modes": ["learning", "work", "sideproject"],
            "active_project_slug": projects[0]["slug"] if projects else None,
            "projects": projects,
        }


    @app.get("/api/chats/{chat_id}/context-meter")
    def chat_context_meter(chat_id: int):
        with get_conn() as conn:
            chat = _require_chat(conn, chat_id)
            project = _require_project(conn, chat["project_id"])
            return _context_meter_payload(conn, chat_id, project)

    @app.get("/api/chats/{chat_id}/context-packet")
    def chat_context_packet(
        chat_id: int,
        max_chars: int = 12000,
        include_recent_messages: bool = True,
        include_runs: bool = True,
        date: str | None = None,
    ):
        packet_date = _validate_iso_date(date) if date else dt_date.today().isoformat()
        with get_conn() as conn:
            chat = _require_chat(conn, chat_id)
            project = _require_project(conn, chat["project_id"])
            return _context_packet_payload(
                conn,
                chat,
                project,
                packet_date=packet_date,
                max_chars=max_chars,
                include_recent_messages=include_recent_messages,
                include_runs=include_runs,
            )


    @app.get("/api/browse")
    def browse_directory(path: str | None = None):
        """List subdirectories of a given path (restricted to home dir for security)."""
        home = Path.home().resolve()
        target = Path(path).expanduser().resolve() if path else home
        # Security: restrict to home directory
        try:
            target.relative_to(home)
        except ValueError:
            raise HTTPException(status_code=403, detail="Cesta je mimo domáceho adresára")
        if not target.exists():
            raise HTTPException(status_code=404, detail="Adresár neexistuje")
        if not target.is_dir():
            raise HTTPException(status_code=400, detail="Cesta nie je adresár")
        try:
            entries = sorted(target.iterdir(), key=lambda e: (not e.is_dir(), e.name.lower()))
            directories = [
                {"name": e.name, "path": str(e), "is_dir": True}
                for e in entries
                if e.is_dir() and not e.name.startswith(".")
            ]
            return {"path": str(target), "parent": str(target.parent) if str(target.parent) != str(target) else None, "directories": directories}
        except PermissionError:
            raise HTTPException(status_code=403, detail="Prístup zamietnutý")


    def _create_run_for_chat(conn, chat_id: int, prompt: str, explicit_permission: bool = False, context_tier: str | None = None) -> dict:
        chat = _require_chat(conn, chat_id)
        project = _require_project(conn, chat["project_id"])
        run_mode = project["mode_default"]
        project_context = _read_project_context(project)
        source_root_raw = str(project.get("source_root") or "").strip()
        source_root_path = (
            _validate_source_root(source_root_raw, app.state.allowed_source_roots)
            if source_root_raw
            else None
        )
        base_commit = _git_head_commit(source_root_path) if source_root_raw else _git_head_commit()
        cur = conn.execute(
            "INSERT INTO runs(chat_id, status, mode, prompt, current_stage, stage_status, base_commit) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (chat_id, "queued", run_mode, prompt, "input", "active", base_commit or None),
        )
        run_id = cur.lastrowid
        retrieval_root = source_root_path or app.state.workspace_root
        project_map_docs = load_project_map_docs(retrieval_root)
        retrieved_context_chunks = load_retrieved_context_chunks(retrieval_root, prompt)
        symbol_index = load_symbol_index(retrieval_root, prompt)
        workflow_policies = load_workflow_policies(app.state.workspace_root)
        runtime_contracts = load_runtime_contracts()
        # M15a -> M17 bridge: auto-generated summaries are fresher than any
        # hand-maintained "current milestone" prose, so feed them as context.
        recent_run_summaries = list_run_summaries_by_project(conn, project["id"], limit=3)
        artifact_dir = create_run_artifacts(
            app.state.workspace_root,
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

    @app.get("/api/chats/{chat_id}/messages")
    def list_messages(chat_id: int):
        with get_conn() as conn:
            _require_chat(conn, chat_id)
            messages = [
                row_to_dict(row)
                for row in conn.execute("SELECT * FROM messages WHERE chat_id = ? ORDER BY id", (chat_id,))
            ]
        return {"messages": messages}

    @app.post("/api/chats/{chat_id}/messages", status_code=201)
    def create_message(chat_id: int, body: MessageCreate):
        with get_conn() as conn:
            _require_chat(conn, chat_id)
            cur = conn.execute(
                "INSERT INTO messages(chat_id, role, content) VALUES (?, ?, ?)",
                (chat_id, body.role, body.content),
            )
            row = conn.execute("SELECT * FROM messages WHERE id = ?", (cur.lastrowid,)).fetchone()
            return row_to_dict(row)

    @app.post("/api/chats/{chat_id}/runs", status_code=201)
    def create_run(chat_id: int, body: RunCreate):
        with get_conn() as conn:
            return _create_run_for_chat(conn, chat_id, body.prompt, explicit_permission=body.explicit_permission, context_tier=body.context_tier)

    @app.post("/api/chats/{chat_id}/run-loop", status_code=201)
    def create_chat_run_loop(chat_id: int, body: ChatRunCreate):
        with get_conn() as conn:
            _require_chat(conn, chat_id)
            cur = conn.execute(
                "INSERT INTO messages(chat_id, role, content) VALUES (?, ?, ?)",
                (chat_id, "user", body.content),
            )
            message = row_to_dict(conn.execute("SELECT * FROM messages WHERE id = ?", (cur.lastrowid,)).fetchone())
            run = _create_run_for_chat(conn, chat_id, body.content, explicit_permission=body.explicit_permission, context_tier=body.context_tier)
            response: dict[str, object] = {"message": message, "run": run, "runtime": None}
            if not body.start_runtime:
                return response
            runtime = _start_runtime_bridge_background(
                conn,
                app.state.db_path,
                run,
                app.state.runtime_command,
                body.timeout_seconds,
                workspace_root=app.state.workspace_root,
                allowed_source_roots=app.state.allowed_source_roots,
                source_root_sandbox_ready=app.state.source_root_sandbox_ready,
                source_root_runtime_command=app.state.source_root_runtime_command,
                source_root_profile=app.state.source_root_sandbox_profile,
                source_root_image=app.state.source_root_sandbox_image,
            )
            updated = row_to_dict(conn.execute("SELECT * FROM runs WHERE id = ?", (run["id"],)).fetchone())
            response.update({"run": updated, "runtime": runtime})
            return response

    @app.get("/api/chats/{chat_id}/runs/latest")
    def latest_run(chat_id: int):
        with get_conn() as conn:
            _require_chat(conn, chat_id)
            row = conn.execute("SELECT * FROM runs WHERE chat_id = ? ORDER BY id DESC LIMIT 1", (chat_id,)).fetchone()
            return {"run": row_to_dict(row) if row else None}


    @app.post("/api/context/classify")
    def classify_context(body: ContextClassifyRequest):
        """Preview which context tier a prompt would get. Used by the UI badge.

        Deterministic and LLM-free, so it is safe to call on every keystroke.
        """
        decision = classify_context_tier(body.prompt, override=body.context_tier)
        return {
            "tier": decision["tier"],
            "budget_tokens": decision["budget_tokens"],
            "override": decision["override"],
            "reason": decision["reason"],
            "signals": decision["signals"],
            "tiers": list(TIER_SEQUENCE),
        }

    @app.get("/api/context/tier-stats")
    def context_tier_stats(limit: int = 100):
        """Observed tier distribution (dry-run data for tuning thresholds)."""
        with get_conn() as conn:
            rows = conn.execute(
                """SELECT payload_json FROM run_events
                   WHERE type = 'context_tier_selected'
                   ORDER BY id DESC LIMIT ?""",
                (max(1, min(limit, 1000)),),
            ).fetchall()
        counts: dict[str, int] = {}
        overrides = 0
        trimmed = 0
        total_chars = 0
        samples: list[dict[str, object]] = []
        for row in rows:
            try:
                payload = json.loads(row["payload_json"])
            except (json.JSONDecodeError, TypeError):
                continue
            tier = str(payload.get("tier") or "?")
            counts[tier] = counts.get(tier, 0) + 1
            overrides += 1 if payload.get("override") else 0
            trimmed += 1 if payload.get("trimmed") else 0
            total_chars += int(payload.get("rendered_chars") or 0)
            if len(samples) < 20:
                samples.append(payload)
        sampled = sum(counts.values())
        return {
            "sampled_runs": sampled,
            "counts": counts,
            "override_count": overrides,
            "trimmed_count": trimmed,
            "avg_rendered_tokens": (total_chars // 4 // sampled) if sampled else 0,
            "samples": samples,
        }


    @app.on_event("startup")
    def _start_token_refresh_monitor() -> None:
        if os.getenv("HELM_TOKEN_AUTO_RESUME", "0") in {"1", "true", "True", "on"}:
            monitor = threading.Thread(
                target=_token_refresh_monitor,
                args=(Path(app.state.db_path), app.state.runtime_command),
                kwargs={"interval_seconds": 30},
                daemon=True,
                name="helm-token-refresh-monitor",
            )
            monitor.start()

    return app


def _require_chat(conn, chat_id: int) -> dict:
    row = conn.execute("SELECT * FROM chats WHERE id = ?", (chat_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Chat not found")
    return row_to_dict(row)


def _normalize_project_roots(conn, workspace_root: Path) -> None:
    workspace_root = Path(workspace_root).expanduser().resolve()
    for row in conn.execute("SELECT * FROM projects ORDER BY id"):
        project = row_to_dict(row)
        root = str(project.get("root_path") or "")
        safe = False
        if root:
            try:
                resolved = Path(root).expanduser().resolve()
                safe = resolved == workspace_root or workspace_root in resolved.parents
            except OSError:
                safe = False
        if safe:
            continue
        new_root = create_project_workspace(workspace_root, project["slug"], project["name"], project["mode_default"])
        conn.execute("UPDATE projects SET root_path = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?", (str(new_root), project["id"]))


def _token_refresh_monitor(db_path: Path, runtime_command: tuple[str, ...], interval_seconds: int = 30) -> None:
    """Background thread: auto-resume runs waiting for token refresh."""
    import time
    while True:
        time.sleep(interval_seconds)
        try:
            _process_token_refresh_waiters(db_path, runtime_command)
        except Exception:
            pass


def _process_token_refresh_waiters(db_path: Path, runtime_command: tuple[str, ...]) -> None:
    from datetime import datetime, timezone
    with connect(db_path) as conn:
        now = datetime.now(timezone.utc).isoformat()
        rows = conn.execute(
            """
            SELECT id, chat_id, artifact_path, token_refresh_at FROM runs
            WHERE waiting_for_tokens = 1 AND token_refresh_at IS NOT NULL AND token_refresh_at <= ?
            """,
            (now,),
        ).fetchall()
        for row in rows:
            run = row_to_dict(row)
            status = str(run.get("status") or "").lower()
            if status != "waiting_for_tokens":
                continue
            if run.get("artifact_path"):
                artifact_path = Path(run["artifact_path"])
                prompt = run.get("prompt") or ""
                input_path = artifact_path / "input.md"
                runtime_prompt = (
                    f"Token quota refreshed — resuming Helm runtime. "
                    f"Original prompt: {prompt[:500]}. "
                    f"Read `{input_path}` for full context and continue where you left off."
                )
                try:
                    subprocess.Popen(
                        [*runtime_command, runtime_prompt],
                        text=True,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,
                        cwd=str(artifact_path),
                    )
                    conn.execute(
                        "UPDATE runs SET waiting_for_tokens = 0, token_refresh_at = NULL, status = 'running', current_stage = 'execute', stage_status = 'active', error = NULL WHERE id = ?",
                        (run["id"],),
                    )
                except OSError:
                    pass


# Signals that a run touched the outside world. Filip's standing rule is that
# external actions always need explicit approval, so these never auto-complete.


# Values under these keys routinely carry secrets (API keys in shell commands,
# tokens in URLs, PII in prompts). Summaries are persisted and served over the
# events/live APIs, so redact rather than truncate.
WORKSPACE_TREE_MAX_ENTRIES = 400
WORKSPACE_TREE_SKIP_DIRS = {".git", "__pycache__", "node_modules", ".pytest_cache", ".venv", "venv", "snapshots"}


def _workspace_entries(root: Path, target: Path, depth: int) -> list[dict[str, object]]:
    """List bounded directory entries under target, relative to root."""
    entries: list[dict[str, object]] = []
    visited: set[Path] = set()

    def walk(current: Path, level: int) -> None:
        if level > depth or len(entries) >= WORKSPACE_TREE_MAX_ENTRIES:
            return
        try:
            real = current.resolve()
            real.relative_to(root)
        except (OSError, RuntimeError, ValueError):
            return
        if real in visited:
            return  # symlink cycle guard
        visited.add(real)
        try:
            children = sorted(current.iterdir(), key=lambda p: (p.is_file(), p.name.lower()))
        except OSError:
            return
        for child in children:
            if len(entries) >= WORKSPACE_TREE_MAX_ENTRIES:
                return
            if child.name.startswith(".") or child.name in WORKSPACE_TREE_SKIP_DIRS:
                continue
            try:
                resolved_child = child.resolve()
                resolved_child.relative_to(root)
                relative = str(child.relative_to(root))
            except (OSError, RuntimeError, ValueError):
                continue
            is_dir = resolved_child.is_dir()
            record: dict[str, object] = {
                "name": child.name,
                "path": relative,
                "type": "dir" if is_dir else "file",
                "depth": level,
            }
            if not is_dir:
                try:
                    record["size"] = child.stat().st_size
                except OSError:
                    record["size"] = 0
            entries.append(record)
            if is_dir:
                walk(child, level + 1)

    walk(target, 1)
    return entries


app = create_app()
