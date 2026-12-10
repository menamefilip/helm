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

DEFAULT_DB = Path(os.getenv("BOB_WORKSPACE_DB", str(Path.home() / "ObsidianVault" / "helm" / "dev" / "data" / "dev" / "workspace.db")))
DEFAULT_WORKSPACE_ROOT = Path(os.getenv("HELM_WORKSPACE_ROOT", str(Path.home() / "ObsidianVault" / "helm" / "workspace-dev")))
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

    @app.get("/health")
    def health():
        return {
            "status": "ok",
            "service": "helm-api",
            "env": HELM_ENV,
            "label": HELM_ENV_LABEL,
        }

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

    @app.get("/api/settings")
    def get_settings():
        with get_conn() as conn:
            return _settings_payload(conn)

    @app.patch("/api/settings")
    def update_settings(body: SettingsUpdate):
        fields = body.model_dump(exclude_unset=True)
        if not fields:
            raise HTTPException(status_code=400, detail="No settings updates provided")
        with get_conn() as conn:
            if body.safety_policy_enabled is not None:
                conn.execute(
                    "INSERT INTO app_settings(key, value, updated_at) VALUES ('safety_policy_enabled', ?, CURRENT_TIMESTAMP) ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = CURRENT_TIMESTAMP",
                    ('1' if body.safety_policy_enabled else '0',),
                )
            if body.theme_id is not None:
                _set_app_setting(conn, "theme_id", body.theme_id)
            return _settings_payload(conn)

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

    @app.get("/api/goals/visions")
    def list_goal_visions():
        with get_conn() as conn:
            return {"visions": [row_to_dict(row) for row in conn.execute("SELECT * FROM goal_visions ORDER BY id")]}

    @app.post("/api/goals/visions", status_code=201)
    def create_goal_vision(body: GoalVisionCreate):
        with get_conn() as conn:
            cur = conn.execute(
                "INSERT INTO goal_visions(title, body, status) VALUES (?, ?, ?)",
                (body.title.strip(), body.body, body.status),
            )
            return row_to_dict(conn.execute("SELECT * FROM goal_visions WHERE id = ?", (cur.lastrowid,)).fetchone())

    @app.patch("/api/goals/visions/{vision_id}")
    def update_goal_vision(vision_id: int, body: GoalVisionUpdate):
        fields = {key: value for key, value in body.model_dump(exclude_unset=True).items()}
        if not fields:
            raise HTTPException(status_code=400, detail="No vision updates provided")
        with get_conn() as conn:
            _require_goal_vision(conn, vision_id)
            assignments = ", ".join(f"{key} = ?" for key in fields) + ", updated_at = CURRENT_TIMESTAMP"
            conn.execute(f"UPDATE goal_visions SET {assignments} WHERE id = ?", (*fields.values(), vision_id))
            return row_to_dict(conn.execute("SELECT * FROM goal_visions WHERE id = ?", (vision_id,)).fetchone())

    @app.get("/api/daily-plan/{date}")
    def get_daily_plan(date: str):
        date = _validate_iso_date(date)
        with get_conn() as conn:
            plan = _get_or_create_daily_plan(conn, date)
            return _daily_plan_payload(conn, plan)

    @app.put("/api/daily-plan/{date}")
    def upsert_daily_plan(date: str, body: DailyPlanUpdate):
        date = _validate_iso_date(date)
        with get_conn() as conn:
            plan = _get_or_create_daily_plan(conn, date)
            conn.execute(
                "UPDATE daily_plans SET focus = ?, notes = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (body.focus, body.notes, plan["id"]),
            )
            return row_to_dict(conn.execute("SELECT * FROM daily_plans WHERE id = ?", (plan["id"],)).fetchone())

    @app.post("/api/daily-plan/{date}/items", status_code=201)
    def create_daily_plan_item(date: str, body: DailyPlanItemCreate):
        date = _validate_iso_date(date)
        with get_conn() as conn:
            plan = _get_or_create_daily_plan(conn, date)
            _validate_daily_plan_links(conn, body.goal_id, body.everyday_item_id)
            cur = conn.execute(
                """
                INSERT INTO daily_plan_items(daily_plan_id, everyday_item_id, goal_id, title, status, sort_order)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (plan["id"], body.everyday_item_id, body.goal_id, body.title.strip(), body.status, body.sort_order),
            )
            return _daily_plan_item_to_dict(conn.execute(_DAILY_PLAN_ITEM_SELECT + " WHERE daily_plan_items.id = ?", (cur.lastrowid,)).fetchone())

    @app.patch("/api/daily-plan/items/{item_id}")
    def update_daily_plan_item(item_id: int, body: DailyPlanItemUpdate):
        fields = {key: value for key, value in body.model_dump(exclude_unset=True).items()}
        _reject_null_fields(fields, {"title", "status", "sort_order"})
        if not fields:
            raise HTTPException(status_code=400, detail="No daily plan item updates provided")
        with get_conn() as conn:
            existing = conn.execute("SELECT id FROM daily_plan_items WHERE id = ?", (item_id,)).fetchone()
            if existing is None:
                raise HTTPException(status_code=404, detail="Daily plan item not found")
            _validate_daily_plan_links(conn, fields.get("goal_id"), fields.get("everyday_item_id"))
            assignments = ", ".join(f"{key} = ?" for key in fields) + ", updated_at = CURRENT_TIMESTAMP"
            conn.execute(f"UPDATE daily_plan_items SET {assignments} WHERE id = ?", (*fields.values(), item_id))
            return _daily_plan_item_to_dict(conn.execute(_DAILY_PLAN_ITEM_SELECT + " WHERE daily_plan_items.id = ?", (item_id,)).fetchone())

    @app.get("/api/everyday")
    def everyday_workspace():
        with get_conn() as conn:
            return _everyday_payload(conn)

    @app.post("/api/everyday/items", status_code=201)
    def create_everyday_item(body: EverydayItemCreate):
        with get_conn() as conn:
            if body.project_id is not None:
                _require_project(conn, body.project_id)
            if body.goal_id is not None:
                _require_project_goal(conn, body.goal_id)
            cur = conn.execute(
                """
                INSERT INTO everyday_items(title, body, kind, bucket, status, priority, project_id, goal_id, due_date)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (body.title, body.body, body.kind, body.bucket, body.status, body.priority, body.project_id, body.goal_id, body.due_date),
            )
            return _everyday_item_to_dict(conn.execute(_EVERYDAY_SELECT + " WHERE everyday_items.id = ?", (cur.lastrowid,)).fetchone())

    @app.patch("/api/everyday/items/{item_id}")
    def update_everyday_item(item_id: int, body: EverydayItemUpdate):
        fields = {key: value for key, value in body.model_dump(exclude_unset=True).items()}
        if not fields:
            raise HTTPException(status_code=400, detail="No item updates provided")
        with get_conn() as conn:
            existing = conn.execute("SELECT id FROM everyday_items WHERE id = ?", (item_id,)).fetchone()
            if existing is None:
                raise HTTPException(status_code=404, detail="Everyday item not found")
            if "project_id" in fields and fields["project_id"] is not None:
                _require_project(conn, fields["project_id"])
            if "goal_id" in fields and fields["goal_id"] is not None:
                _require_project_goal(conn, fields["goal_id"])
            assignments = ", ".join(f"{key} = ?" for key in fields) + ", updated_at = CURRENT_TIMESTAMP"
            conn.execute(f"UPDATE everyday_items SET {assignments} WHERE id = ?", (*fields.values(), item_id))
            return _everyday_item_to_dict(conn.execute(_EVERYDAY_SELECT + " WHERE everyday_items.id = ?", (item_id,)).fetchone())


    @app.get("/api/memory")
    def list_memory(project_id: int | None = None, chat_id: int | None = None, kind: str | None = None, status: str = "active"):
        if status not in {"active", "archived", "superseded", "all"}:
            raise HTTPException(status_code=400, detail="Invalid memory status")
        with get_conn() as conn:
            clauses = []
            params: list = []
            if status != "all":
                clauses.append("status = ?")
                params.append(status)
            if project_id is not None:
                _require_project(conn, project_id)
                clauses.append("project_id = ?")
                params.append(project_id)
            if chat_id is not None:
                _require_chat(conn, chat_id)
                clauses.append("chat_id = ?")
                params.append(chat_id)
            if kind is not None:
                clauses.append("kind = ?")
                params.append(kind)
            query = "SELECT * FROM memory_items"
            if clauses:
                query += " WHERE " + " AND ".join(clauses)
            query += " ORDER BY id DESC LIMIT 50"
            return {"items": [_memory_item_to_dict(row) for row in conn.execute(query, tuple(params))]}

    @app.post("/api/memory", status_code=201)
    def create_memory_item(body: MemoryItemCreate):
        with get_conn() as conn:
            _validate_memory_links(conn, body.project_id, body.chat_id)
            cur = conn.execute(
                """
                INSERT INTO memory_items(scope, kind, content, project_id, chat_id, source, confidence, status, metadata_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, 'active', ?)
                """,
                (
                    body.scope,
                    body.kind,
                    body.content.strip(),
                    body.project_id,
                    body.chat_id,
                    body.source,
                    body.confidence,
                    json.dumps(body.metadata or {}, ensure_ascii=False),
                ),
            )
            return _memory_item_to_dict(conn.execute("SELECT * FROM memory_items WHERE id = ?", (cur.lastrowid,)).fetchone())

    @app.patch("/api/memory/{memory_id}")
    def update_memory_item(memory_id: int, body: MemoryItemUpdate):
        fields = {key: value for key, value in body.model_dump(exclude_unset=True).items()}
        _reject_null_fields(fields, {"content", "scope", "kind", "source", "confidence", "status"})
        if not fields:
            raise HTTPException(status_code=400, detail="No memory updates provided")
        metadata = fields.pop("metadata", None) if "metadata" in fields else None
        with get_conn() as conn:
            existing = _require_memory_item(conn, memory_id)
            merged_project_id = fields.get("project_id", existing.get("project_id"))
            merged_chat_id = fields.get("chat_id", existing.get("chat_id"))
            if merged_project_id is not None or merged_chat_id is not None:
                _validate_memory_links(conn, merged_project_id, merged_chat_id)
            assignments = []
            values = []
            for key, value in fields.items():
                assignments.append(f"{key} = ?")
                values.append(value.strip() if key == "content" and isinstance(value, str) else value)
            if metadata is not None:
                assignments.append("metadata_json = ?")
                values.append(json.dumps(metadata, ensure_ascii=False))
            assignments.append("updated_at = CURRENT_TIMESTAMP")
            conn.execute(f"UPDATE memory_items SET {', '.join(assignments)} WHERE id = ?", (*values, memory_id))
            return _memory_item_to_dict(conn.execute("SELECT * FROM memory_items WHERE id = ?", (memory_id,)).fetchone())



    @app.get("/api/telegram/sync")
    def telegram_sync_snapshot():
        with get_conn() as conn:
            return _telegram_sync_payload(conn)

    @app.patch("/api/telegram/sync/settings")
    def update_telegram_sync_settings(body: TelegramSyncSettingsUpdate):
        fields = body.model_dump(exclude_unset=True)
        if not fields:
            raise HTTPException(status_code=400, detail="No Telegram sync settings provided")
        with get_conn() as conn:
            if body.auto_sync_enabled is not None:
                _set_app_setting(conn, "telegram_auto_sync_enabled", "1" if body.auto_sync_enabled else "0")
            if body.sync_interval_seconds is not None:
                _set_app_setting(conn, "telegram_sync_interval_seconds", str(body.sync_interval_seconds))
            _set_app_setting(conn, "telegram_read_allowed", "1")
            _set_app_setting(conn, "telegram_auto_send_allowed", "0")
            return _telegram_sync_payload(conn)

    @app.get("/api/telegram/inbox")
    def list_telegram_inbox(status: str | None = None):
        if status and status not in {"new", "triaged", "captured", "routed", "archived"}:
            raise HTTPException(status_code=400, detail="Invalid Telegram inbox status")
        with get_conn() as conn:
            query = "SELECT * FROM telegram_inbox"
            params: tuple[str, ...] = ()
            if status:
                query += " WHERE status = ?"
                params = (status,)
            query += " ORDER BY id DESC LIMIT 50"
            return {"items": [_telegram_inbox_to_dict(row) for row in conn.execute(query, params)]}

    @app.post("/api/telegram/inbox", status_code=201)
    def create_telegram_inbox_item(body: TelegramInboxCreate):
        with get_conn() as conn:
            if body.chat_id is not None:
                _require_chat(conn, body.chat_id)
            metadata = {**(body.metadata or {}), "local_only": True, "dry_run": body.source != "telegram"}
            try:
                cur = conn.execute(
                    """
                    INSERT INTO telegram_inbox(source, external_chat_id, external_thread_id, external_message_id, sender_name, sender_username, content, status, chat_id, metadata_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?, 'new', ?, ?)
                    """,
                    (
                        body.source,
                        body.external_chat_id,
                        body.external_thread_id,
                        body.external_message_id,
                        body.sender_name,
                        body.sender_username,
                        body.content,
                        body.chat_id,
                        json.dumps(metadata, ensure_ascii=False),
                    ),
                )
            except sqlite3.IntegrityError as exc:
                if body.external_chat_id and body.external_message_id:
                    raise HTTPException(status_code=409, detail="Telegram inbox message already exists") from exc
                raise
            return _telegram_inbox_to_dict(conn.execute("SELECT * FROM telegram_inbox WHERE id = ?", (cur.lastrowid,)).fetchone())

    @app.patch("/api/telegram/inbox/{inbox_id}")
    def update_telegram_inbox_item(inbox_id: int, body: TelegramInboxUpdate):
        fields = {key: value for key, value in body.model_dump(exclude_unset=True).items()}
        _reject_null_fields(fields, {"status"})
        if not fields:
            raise HTTPException(status_code=400, detail="No Telegram inbox updates provided")
        with get_conn() as conn:
            _require_telegram_inbox(conn, inbox_id)
            if "chat_id" in fields and fields["chat_id"] is not None:
                _require_chat(conn, fields["chat_id"])
            assignments = ", ".join(f"{key} = ?" for key in fields) + ", updated_at = CURRENT_TIMESTAMP"
            conn.execute(f"UPDATE telegram_inbox SET {assignments} WHERE id = ?", (*fields.values(), inbox_id))
            return _telegram_inbox_to_dict(conn.execute("SELECT * FROM telegram_inbox WHERE id = ?", (inbox_id,)).fetchone())

    @app.post("/api/telegram/inbox/{inbox_id}/capture", status_code=201)
    def capture_telegram_inbox_item(inbox_id: int, body: TelegramCaptureRequest):
        with get_conn() as conn:
            inbox = _require_telegram_inbox(conn, inbox_id)
            if inbox.get("everyday_item_id"):
                existing = conn.execute(_EVERYDAY_SELECT + " WHERE everyday_items.id = ?", (inbox["everyday_item_id"],)).fetchone()
                if existing is not None:
                    return JSONResponse(
                        status_code=200,
                        content={"inbox_item": _telegram_inbox_to_dict(conn.execute("SELECT * FROM telegram_inbox WHERE id = ?", (inbox_id,)).fetchone()), "everyday_item": _everyday_item_to_dict(existing)},
                    )
            if body.project_id is not None:
                _require_project(conn, body.project_id)
            if body.goal_id is not None:
                goal = _require_project_goal(conn, body.goal_id)
                if body.project_id is not None and goal["project_id"] != body.project_id:
                    raise HTTPException(status_code=400, detail="Goal must belong to selected project")
            title = inbox["content"].strip().splitlines()[0][:180]
            cur = conn.execute(
                """
                INSERT INTO everyday_items(title, body, kind, bucket, status, priority, project_id, goal_id)
                VALUES (?, ?, 'note', ?, 'open', 2, ?, ?)
                """,
                (title, inbox["content"], body.bucket, body.project_id, body.goal_id),
            )
            conn.execute(
                "UPDATE telegram_inbox SET status = 'captured', everyday_item_id = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (cur.lastrowid, inbox_id),
            )
            return {
                "inbox_item": _telegram_inbox_to_dict(conn.execute("SELECT * FROM telegram_inbox WHERE id = ?", (inbox_id,)).fetchone()),
                "everyday_item": _everyday_item_to_dict(conn.execute(_EVERYDAY_SELECT + " WHERE everyday_items.id = ?", (cur.lastrowid,)).fetchone()),
            }

    @app.get("/api/telegram/outbox")
    def list_telegram_outbox(status: str | None = None):
        if status and status not in {"draft", "ready", "cancelled", "archived"}:
            raise HTTPException(status_code=400, detail="Invalid Telegram outbox status")
        with get_conn() as conn:
            query = "SELECT * FROM telegram_outbox"
            params: tuple[str, ...] = ()
            if status:
                query += " WHERE status = ?"
                params = (status,)
            query += " ORDER BY id DESC LIMIT 50"
            return {"items": [_telegram_outbox_to_dict(row) for row in conn.execute(query, params)]}

    @app.post("/api/telegram/outbox", status_code=201)
    def create_telegram_outbox_draft(body: TelegramOutboxCreate):
        with get_conn() as conn:
            if body.chat_id is not None:
                _require_chat(conn, body.chat_id)
            if body.run_id is not None:
                _require_run_with_artifacts(conn, body.run_id)
            metadata = {**(body.metadata or {}), "local_only": True, "external_send_blocked": True, "requires_explicit_approval": True}
            cur = conn.execute(
                """
                INSERT INTO telegram_outbox(kind, status, target_label, external_chat_id, external_thread_id, content, run_id, chat_id, metadata_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    body.kind,
                    body.status,
                    body.target_label,
                    body.external_chat_id,
                    body.external_thread_id,
                    body.content,
                    body.run_id,
                    body.chat_id,
                    json.dumps(metadata, ensure_ascii=False),
                ),
            )
            return _telegram_outbox_to_dict(conn.execute("SELECT * FROM telegram_outbox WHERE id = ?", (cur.lastrowid,)).fetchone())

    @app.patch("/api/telegram/outbox/{outbox_id}")
    def update_telegram_outbox_draft(outbox_id: int, body: TelegramOutboxUpdate):
        fields = {key: value for key, value in body.model_dump(exclude_unset=True).items()}
        _reject_null_fields(fields, {"content", "status", "target_label"})
        if not fields:
            raise HTTPException(status_code=400, detail="No Telegram outbox updates provided")
        with get_conn() as conn:
            _require_telegram_outbox(conn, outbox_id)
            assignments = ", ".join(f"{key} = ?" for key in fields) + ", updated_at = CURRENT_TIMESTAMP"
            conn.execute(f"UPDATE telegram_outbox SET {assignments} WHERE id = ?", (*fields.values(), outbox_id))
            return _telegram_outbox_to_dict(conn.execute("SELECT * FROM telegram_outbox WHERE id = ?", (outbox_id,)).fetchone())

    @app.post("/api/projects", status_code=201)
    def create_project(body: ProjectCreate):
        with get_conn() as conn:
            slug = _unique_project_slug(conn, body.name)
            root_path = str(create_project_workspace(app.state.workspace_root, slug, body.name, body.mode_default))
            cur = conn.execute(
                "INSERT INTO projects(name, slug, description, root_path, mode_default) VALUES (?, ?, ?, ?, ?)",
                (body.name, slug, body.description, root_path, body.mode_default),
            )
            project_id = cur.lastrowid
            conn.execute(
                "INSERT INTO chats(project_id, title, mode) VALUES (?, ?, ?)",
                (project_id, "Main", body.mode_default),
            )
            row = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
            return row_to_dict(row)

    @app.put("/api/projects/{project_id}/source-root")
    def update_project_source_root(project_id: int, body: ProjectSourceRootUpdate):
        with get_conn() as conn:
            project = _require_project(conn, project_id)
            if body.source_root is None or not body.source_root.strip():
                source_root = ""
            else:
                source_root = str(_validate_source_root(body.source_root, app.state.allowed_source_roots))
            active_run = conn.execute(
                """
                SELECT 1 FROM runs
                JOIN chats ON chats.id = runs.chat_id
                WHERE chats.project_id = ? AND runs.status IN ('running', 'waiting_for_tokens')
                LIMIT 1
                """,
                (project_id,),
            ).fetchone()
            if active_run and source_root != str(project.get("source_root") or ""):
                raise HTTPException(status_code=409, detail="Cannot change source root while a project run is active")
            conn.execute(
                "UPDATE projects SET source_root = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (source_root, project_id),
            )
            return row_to_dict(conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone())

    @app.post("/api/projects/{project_id}/chats", status_code=201)
    def create_chat(project_id: int, body: ChatCreate):
        with get_conn() as conn:
            project = conn.execute("SELECT id, mode_default FROM projects WHERE id = ?", (project_id,)).fetchone()
            if project is None:
                raise HTTPException(status_code=404, detail="Project not found")
            chat_mode = project["mode_default"]
            session_id = str(uuid.uuid4())
            cur = conn.execute(
                "INSERT INTO chats(project_id, title, mode, hermes_session_id) VALUES (?, ?, ?, ?)",
                (project_id, body.title, chat_mode, session_id),
            )
            row = conn.execute("SELECT id, title, mode, hermes_session_id, archived, created_at, updated_at FROM chats WHERE id = ?", (cur.lastrowid,)).fetchone()
            return row_to_dict(row)

    @app.delete("/api/projects/{project_id}/chats/{chat_id}")
    def delete_chat(project_id: int, chat_id: int):
        with get_conn() as conn:
            _require_project(conn, project_id)
            chat = conn.execute("SELECT id FROM chats WHERE id = ? AND project_id = ?", (chat_id, project_id)).fetchone()
            if chat is None:
                raise HTTPException(status_code=404, detail="Chat not found")
            conn.execute("DELETE FROM messages WHERE chat_id = ?", (chat_id,))
            conn.execute("DELETE FROM runs WHERE chat_id = ?", (chat_id,))
            conn.execute("DELETE FROM chats WHERE id = ?", (chat_id,))
            return {"deleted": True, "chat_id": chat_id}

    @app.delete("/api/projects/{project_id}")
    def delete_project(project_id: int):
        with get_conn() as conn:
            _require_project(conn, project_id)
            chats = conn.execute("SELECT id FROM chats WHERE project_id = ?", (project_id,)).fetchall()
            for chat in chats:
                conn.execute("DELETE FROM messages WHERE chat_id = ?", (chat["id"],))
                conn.execute("DELETE FROM runs WHERE chat_id = ?", (chat["id"],))
            conn.execute("DELETE FROM chats WHERE project_id = ?", (project_id,))
            conn.execute("DELETE FROM project_goals WHERE project_id = ?", (project_id,))
            conn.execute("DELETE FROM project_tasks WHERE project_id = ?", (project_id,))
            conn.execute("DELETE FROM project_notes WHERE project_id = ?", (project_id,))
            conn.execute("DELETE FROM project_files WHERE project_id = ?", (project_id,))
            conn.execute("DELETE FROM project_stage_defaults WHERE project_id = ?", (project_id,))
            conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))
            # A project's root_path may be an imported user folder. Removing the
            # Helm record must never recursively delete user-owned files.
            return {"deleted": True, "project_id": project_id}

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

    @app.post("/api/projects/open", status_code=201)
    def open_existing_folder(body: ProjectOpen):
        """Register an existing directory inside the user's home as a project."""
        home = Path.home().resolve()
        folder_path = Path(body.path).expanduser().resolve()
        try:
            relative_path = folder_path.relative_to(home)
        except ValueError:
            raise HTTPException(status_code=403, detail="Cesta je mimo domáceho adresára")
        if not relative_path.parts:
            raise HTTPException(status_code=403, detail="Domovský adresár nemožno otvoriť ako projekt")
        if not folder_path.exists() or not folder_path.is_dir():
            raise HTTPException(status_code=404, detail="Adresár neexistuje")
        name = body.name or folder_path.name
        with get_conn() as conn:
            slug = _unique_project_slug(conn, name)
            root_path = str(folder_path)
            cur = conn.execute(
                "INSERT INTO projects(name, slug, description, root_path, mode_default) VALUES (?, ?, ?, ?, ?)",
                (name, slug, body.description or f"Existujúci adresár: {root_path}", root_path, body.mode_default),
            )
            project_id = cur.lastrowid
            conn.execute(
                "INSERT INTO chats(project_id, title, mode) VALUES (?, ?, ?)",
                (project_id, "Main", body.mode_default),
            )
            row = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
            return row_to_dict(row)

    @app.get("/api/projects/{project_id}/workspace")
    def get_project_workspace(project_id: int):
        with get_conn() as conn:
            project = _require_project(conn, project_id)
            return _project_workspace_payload(conn, project)

    @app.put("/api/projects/{project_id}/context")
    def update_project_context(project_id: int, body: ProjectContextUpdate):
        with get_conn() as conn:
            project = _require_project(conn, project_id)
            path = _project_context_path(project)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(body.content, encoding="utf-8")
            return {"path": str(path), "content": body.content, "size": path.stat().st_size}

    @app.post("/api/projects/{project_id}/goals", status_code=201)
    def create_project_goal(project_id: int, body: ProjectGoalCreate):
        with get_conn() as conn:
            _require_project(conn, project_id)
            _validate_project_goal_links(conn, project_id, body.vision_id, body.parent_goal_id)
            cur = conn.execute(
                """
                INSERT INTO project_goals(project_id, vision_id, parent_goal_id, title, description, horizon, status, target_date)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (project_id, body.vision_id, body.parent_goal_id, body.title.strip(), body.description, body.horizon, body.status, body.target_date),
            )
            return _project_goal_to_dict(conn, cur.lastrowid)

    @app.patch("/api/projects/{project_id}/goals/{goal_id}")
    def update_project_goal(project_id: int, goal_id: int, body: ProjectGoalUpdate):
        fields = {key: value for key, value in body.model_dump(exclude_unset=True).items()}
        _reject_null_fields(fields, {"title", "description", "status", "horizon"})
        if not fields:
            raise HTTPException(status_code=400, detail="No goal updates provided")
        with get_conn() as conn:
            _require_project(conn, project_id)
            existing = _require_project_goal(conn, goal_id)
            if existing["project_id"] != project_id:
                raise HTTPException(status_code=404, detail="Project goal not found")
            _validate_project_goal_links(conn, project_id, fields.get("vision_id"), fields.get("parent_goal_id"), goal_id=goal_id)
            assignments = ", ".join(f"{key} = ?" for key in fields) + ", updated_at = CURRENT_TIMESTAMP"
            conn.execute(f"UPDATE project_goals SET {assignments} WHERE id = ? AND project_id = ?", (*fields.values(), goal_id, project_id))
            return _project_goal_to_dict(conn, goal_id)

    @app.post("/api/projects/{project_id}/tasks", status_code=201)
    def create_project_task(project_id: int, body: ProjectTaskCreate):
        with get_conn() as conn:
            _require_project(conn, project_id)
            cur = conn.execute(
                "INSERT INTO project_tasks(project_id, title, notes, status, priority, due_date) VALUES (?, ?, ?, ?, ?, ?)",
                (project_id, body.title, body.notes, body.status, body.priority, body.due_date),
            )
            return row_to_dict(conn.execute("SELECT * FROM project_tasks WHERE id = ?", (cur.lastrowid,)).fetchone())

    @app.patch("/api/projects/{project_id}/tasks/{task_id}")
    def update_project_task(project_id: int, task_id: int, body: ProjectTaskUpdate):
        fields = {key: value for key, value in body.model_dump(exclude_unset=True).items() if value is not None}
        if not fields:
            raise HTTPException(status_code=400, detail="No task updates provided")
        with get_conn() as conn:
            _require_project(conn, project_id)
            existing = conn.execute("SELECT id FROM project_tasks WHERE id = ? AND project_id = ?", (task_id, project_id)).fetchone()
            if existing is None:
                raise HTTPException(status_code=404, detail="Project task not found")
            assignments = ", ".join(f"{key} = ?" for key in fields) + ", updated_at = CURRENT_TIMESTAMP"
            conn.execute(f"UPDATE project_tasks SET {assignments} WHERE id = ? AND project_id = ?", (*fields.values(), task_id, project_id))
            return row_to_dict(conn.execute("SELECT * FROM project_tasks WHERE id = ?", (task_id,)).fetchone())


    @app.get("/api/projects/{project_id}/team-workflows")
    def list_team_workflows(project_id: int, status: str = "active"):
        if status not in {"active", "paused", "done", "archived", "all"}:
            raise HTTPException(status_code=400, detail="Invalid team workflow status")
        with get_conn() as conn:
            _require_project(conn, project_id)
            query = "SELECT * FROM team_workflows WHERE project_id = ?"
            params: tuple = (project_id,)
            if status != "all":
                query += " AND status = ?"
                params = (project_id, status)
            query += " ORDER BY id DESC LIMIT 20"
            return {"workflows": [_team_workflow_to_dict(conn, row) for row in conn.execute(query, params)]}

    @app.post("/api/projects/{project_id}/team-workflows", status_code=201)
    def create_team_workflow(project_id: int, body: TeamWorkflowCreate):
        with get_conn() as conn:
            _require_project(conn, project_id)
            if body.chat_id is not None:
                chat = _require_chat(conn, body.chat_id)
                if chat["project_id"] != project_id:
                    raise HTTPException(status_code=400, detail="Chat must belong to selected project")
            if body.run_id is not None:
                run = _require_run_with_artifacts(conn, body.run_id)
                run_chat = _require_chat(conn, run["chat_id"])
                if run_chat["project_id"] != project_id:
                    raise HTTPException(status_code=400, detail="Run must belong to selected project")
            cur = conn.execute(
                """
                INSERT INTO team_workflows(project_id, chat_id, run_id, title, status, current_role)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (project_id, body.chat_id, body.run_id, body.title.strip(), body.status, body.current_role),
            )
            if body.run_id is not None:
                run = _require_run_with_artifacts(conn, body.run_id)
                _record_run_event(conn, body.run_id, "team_workflow_created", {"workflow_id": cur.lastrowid, "title": body.title.strip()}, run.get("artifact_path") or None)
            return _team_workflow_to_dict(conn, conn.execute("SELECT * FROM team_workflows WHERE id = ?", (cur.lastrowid,)).fetchone())

    @app.post("/api/runs/{run_id}/team-workflow-template", status_code=201)
    def create_run_team_workflow_template(run_id: int, body: TeamWorkflowTemplateCreate):
        template_steps = [
            ("planner", "Plan scope and split work", "active", "Plan the TEAM run scope and define handoff-ready subtasks. Distinguish assumptions from verified context.", "Plan scope and split work", "running", 10),
            ("executor", "Implement or execute assigned work", "pending", "Executor/implementer self-report belongs here; it is not verified evidence until reviewer/verifier checks it.", "Implement or execute assigned work", "queued", 20),
            ("reviewer", "Review self-report and risks", "pending", "Self-report review: identify gaps, unsafe assumptions, and missing tests before verifier signs off.", "Review executor self-report and risks", "queued", 30),
            ("verifier", "Verify evidence before completion", "pending", "Parent verification requires verified evidence: tests, file reads, browser/API smoke, or concrete artifact handles.", "Verify evidence before completion", "queued", 40),
        ]
        with get_conn() as conn:
            run = _require_run_with_artifacts(conn, run_id)
            chat = _require_chat(conn, run["chat_id"])
            project_id = body.project_id if body.project_id is not None else chat["project_id"]
            if project_id != chat["project_id"]:
                raise HTTPException(status_code=400, detail="Run must belong to selected project")
            _require_project(conn, project_id)
            cur = conn.execute(
                """
                INSERT INTO team_workflows(project_id, chat_id, run_id, title, status, current_role)
                VALUES (?, ?, ?, ?, 'active', 'planner')
                """,
                (project_id, run["chat_id"], run_id, body.title.strip()),
            )
            workflow_id = cur.lastrowid
            for role, title, status, notes, agent_goal, agent_status, sort_order in template_steps:
                conn.execute(
                    """
                    INSERT INTO team_workflow_steps(workflow_id, role, title, status, notes, sort_order, agent_goal, agent_status)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (workflow_id, role, title, status, notes, sort_order, agent_goal, agent_status),
                )
            roles = [role for role, *_ in template_steps]
            _record_run_event(
                conn,
                run_id,
                "team_workflow_template_initialized",
                {"workflow_id": workflow_id, "roles": roles},
                run.get("artifact_path") or None,
            )
            return _team_workflow_to_dict(conn, conn.execute("SELECT * FROM team_workflows WHERE id = ?", (workflow_id,)).fetchone())

    @app.post("/api/team-workflows/{workflow_id}/steps", status_code=201)
    def create_team_workflow_step(workflow_id: int, body: TeamWorkflowStepCreate):
        with get_conn() as conn:
            workflow = _require_team_workflow(conn, workflow_id)
            if body.status == "active":
                conn.execute(
                    "UPDATE team_workflow_steps SET status = 'pending', updated_at = CURRENT_TIMESTAMP WHERE workflow_id = ? AND status = 'active'",
                    (workflow_id,),
                )
                conn.execute(
                    "UPDATE team_workflows SET current_role = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                    (body.role, workflow_id),
                )
            cur = conn.execute(
                """
                INSERT INTO team_workflow_steps(workflow_id, role, title, status, notes, sort_order, agent_goal, agent_status, self_report, verified_evidence)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (workflow_id, body.role, body.title.strip(), body.status, body.notes, body.sort_order, body.agent_goal.strip(), body.agent_status, body.self_report.strip(), body.verified_evidence.strip()),
            )
            if workflow.get("run_id"):
                run = _require_run_with_artifacts(conn, workflow["run_id"])
                _record_run_event(conn, workflow["run_id"], "team_workflow_step_created", {"workflow_id": workflow_id, "step_id": cur.lastrowid, "role": body.role}, run.get("artifact_path") or None)
                if body.agent_goal.strip() or body.agent_status != "queued" or body.self_report.strip() or body.verified_evidence.strip():
                    _record_run_event(
                        conn,
                        workflow["run_id"],
                        "team_agent_task_updated",
                        {
                            "workflow_id": workflow_id,
                            "step_id": cur.lastrowid,
                            "role": body.role,
                            "agent_status": body.agent_status,
                            "self_report_present": bool(body.self_report.strip()),
                            "verified_evidence_present": bool(body.verified_evidence.strip()),
                        },
                        run.get("artifact_path") or None,
                    )
            return _team_workflow_step_to_dict(conn.execute("SELECT * FROM team_workflow_steps WHERE id = ?", (cur.lastrowid,)).fetchone())

    @app.patch("/api/team-workflows/{workflow_id}/steps/{step_id}")
    def update_team_workflow_step(workflow_id: int, step_id: int, body: TeamWorkflowStepUpdate):
        fields = {key: value for key, value in body.model_dump(exclude_unset=True).items()}
        _reject_null_fields(fields, {"role", "title", "status", "notes", "sort_order", "agent_goal", "agent_status", "self_report", "verified_evidence"})
        if not fields:
            raise HTTPException(status_code=400, detail="No team workflow step updates provided")
        with get_conn() as conn:
            workflow = _require_team_workflow(conn, workflow_id)
            existing_step = _require_team_workflow_step(conn, workflow_id, step_id)
            next_role = fields.get("role") or existing_step["role"]
            next_status = fields.get("status") or existing_step["status"]
            if next_status == "active":
                conn.execute(
                    "UPDATE team_workflow_steps SET status = 'pending', updated_at = CURRENT_TIMESTAMP WHERE workflow_id = ? AND id != ? AND status = 'active'",
                    (workflow_id, step_id),
                )
                conn.execute(
                    "UPDATE team_workflows SET current_role = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                    (next_role, workflow_id),
                )
            assignments = ", ".join(f"{key} = ?" for key in fields) + ", updated_at = CURRENT_TIMESTAMP"
            values = [value.strip() if key in {"title", "agent_goal", "self_report", "verified_evidence"} and isinstance(value, str) else value for key, value in fields.items()]
            conn.execute(f"UPDATE team_workflow_steps SET {assignments} WHERE id = ? AND workflow_id = ?", (*values, step_id, workflow_id))
            if next_status != "active" and existing_step["status"] == "active":
                active_step = conn.execute(
                    """
                    SELECT role FROM team_workflow_steps
                    WHERE workflow_id = ? AND status = 'active'
                    ORDER BY sort_order ASC, id ASC
                    LIMIT 1
                    """,
                    (workflow_id,),
                ).fetchone()
                conn.execute(
                    "UPDATE team_workflows SET current_role = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                    (active_step["role"] if active_step else "lead", workflow_id),
                )
            if workflow.get("run_id"):
                run = _require_run_with_artifacts(conn, workflow["run_id"])
                event_fields = dict(fields)
                for bridge_key in ("agent_goal", "self_report", "verified_evidence"):
                    if bridge_key in event_fields:
                        event_fields[f"{bridge_key}_present"] = bool(str(event_fields.pop(bridge_key) or "").strip())
                _record_run_event(conn, workflow["run_id"], "team_workflow_step_updated", {"workflow_id": workflow_id, "step_id": step_id, **event_fields}, run.get("artifact_path") or None)
                if any(key in fields for key in {"agent_goal", "agent_status", "self_report", "verified_evidence"}):
                    updated_step = conn.execute("SELECT * FROM team_workflow_steps WHERE id = ?", (step_id,)).fetchone()
                    _record_run_event(
                        conn,
                        workflow["run_id"],
                        "team_agent_task_updated",
                        {
                            "workflow_id": workflow_id,
                            "step_id": step_id,
                            "role": fields.get("role") or existing_step["role"],
                            "agent_status": fields.get("agent_status") or updated_step["agent_status"],
                            "self_report_present": bool(str((fields.get("self_report") if "self_report" in fields else updated_step["self_report"]) or "").strip()),
                            "verified_evidence_present": bool(str((fields.get("verified_evidence") if "verified_evidence" in fields else updated_step["verified_evidence"]) or "").strip()),
                        },
                        run.get("artifact_path") or None,
                    )
            return _team_workflow_step_to_dict(conn.execute("SELECT * FROM team_workflow_steps WHERE id = ?", (step_id,)).fetchone())

    @app.post("/api/team-workflows/{workflow_id}/steps/{step_id}/spawn", status_code=202)
    def spawn_team_workflow_step(workflow_id: int, step_id: int, body: TeamWorkflowStepSpawn = TeamWorkflowStepSpawn()):
        with get_conn() as conn:
            workflow = _require_team_workflow(conn, workflow_id)
            step = _require_team_workflow_step(conn, workflow_id, step_id)
            if not workflow.get("run_id"):
                raise HTTPException(status_code=400, detail="Workflow must be linked to a run to spawn executor")
            run = _require_run_with_artifacts(conn, workflow["run_id"])
            role = step["role"]
            if role != "executor":
                raise HTTPException(status_code=400, detail="Only executor steps can be spawned")
            if step["spawn_status"] in {"spawning", "spawned"}:
                raise HTTPException(status_code=409, detail="Step is already spawning or spawned")
            command = body.command.strip() or "helmdev -z"
            artifact_path = Path(run["artifact_path"])
            input_path = artifact_path / "input.md"
            runtime_prompt = (
                f"You are the Executor in a Helm TEAM workflow. "
                f"Step goal: {step['agent_goal'] or step['title']}. "
                f"Read the run input at `{input_path}` for full context. "
                f"Complete the assigned work, then save your self-report to `{artifact_path}/executor-report.md`. "
                f"Append progress events to `{artifact_path}/runtime-events.jsonl`."
            )
            conn.execute(
                "UPDATE team_workflow_steps SET spawn_command = ?, spawn_status = 'spawning', agent_status = 'running', updated_at = CURRENT_TIMESTAMP WHERE id = ? AND workflow_id = ?",
                (command, step_id, workflow_id),
            )
            conn.commit()
        cwd = str(artifact_path) if artifact_path is not None else None
        try:
            proc = subprocess.Popen(
                [*command.split(), runtime_prompt],
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                cwd=cwd,
            )
            with get_conn() as conn:
                conn.execute(
                    "UPDATE team_workflow_steps SET spawn_pid = ?, spawn_status = 'spawned', updated_at = CURRENT_TIMESTAMP WHERE id = ? AND workflow_id = ?",
                    (proc.pid, step_id, workflow_id),
                )
            return {
                "spawned": True,
                "step_id": step_id,
                "workflow_id": workflow_id,
                "role": role,
                "pid": proc.pid,
                "command": command,
            }
        except OSError as exc:
            with get_conn() as conn:
                conn.execute(
                    "UPDATE team_workflow_steps SET spawn_status = 'failed', agent_status = 'failed', updated_at = CURRENT_TIMESTAMP WHERE id = ? AND workflow_id = ?",
                    (step_id, workflow_id),
                )
            raise HTTPException(status_code=500, detail=f"Failed to spawn executor: {exc}")

    @app.get("/api/team-workflows/{workflow_id}/steps/{step_id}/spawn")
    def get_team_workflow_spawn_status(workflow_id: int, step_id: int):
        with get_conn() as conn:
            step = _require_team_workflow_step(conn, workflow_id, step_id)
            return {
                "step_id": step_id,
                "workflow_id": workflow_id,
                "role": step["role"],
                "spawn_status": step["spawn_status"],
                "spawn_command": step["spawn_command"],
                "spawn_pid": step["spawn_pid"],
                "agent_status": step["agent_status"],
                "agent_goal": step["agent_goal"],
            }

    @app.post("/api/projects/{project_id}/notes", status_code=201)
    def create_project_note(project_id: int, body: ProjectNoteCreate):
        with get_conn() as conn:
            _require_project(conn, project_id)
            cur = conn.execute(
                "INSERT INTO project_notes(project_id, title, content) VALUES (?, ?, ?)",
                (project_id, body.title, body.content),
            )
            return row_to_dict(conn.execute("SELECT * FROM project_notes WHERE id = ?", (cur.lastrowid,)).fetchone())

    @app.post("/api/projects/{project_id}/files", status_code=201)
    def create_project_file(project_id: int, body: ProjectFileCreate):
        with get_conn() as conn:
            project = _require_project(conn, project_id)
            safe_path = _validate_project_file_path(project, body.path, body.kind)
            cur = conn.execute(
                "INSERT OR REPLACE INTO project_files(project_id, path, label, kind, pinned, updated_at) VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)",
                (project_id, safe_path, body.label, body.kind, 1 if body.pinned else 0),
            )
            row_id = cur.lastrowid
            return _project_file_to_dict(conn.execute("SELECT * FROM project_files WHERE id = ?", (row_id,)).fetchone())

    @app.put("/api/projects/{project_id}/stage-defaults/{stage}")
    def upsert_project_stage_default(project_id: int, stage: str, body: ProjectStageDefaultUpsert):
        stage = _validated_stage(stage)
        with get_conn() as conn:
            _require_project(conn, project_id)
            conn.execute(
                """
                INSERT INTO project_stage_defaults(project_id, stage, instructions, artifact_template)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(project_id, stage) DO UPDATE SET
                    instructions = excluded.instructions,
                    artifact_template = excluded.artifact_template,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (project_id, stage, body.instructions, body.artifact_template),
            )
            return row_to_dict(conn.execute("SELECT * FROM project_stage_defaults WHERE project_id = ? AND stage = ?", (project_id, stage)).fetchone())

    @app.get("/api/workspace/tree")
    def get_workspace_tree(path: str = "", depth: int = 2, project_id: int | None = None):
        root = Path(app.state.workspace_root).resolve()
        if project_id is not None:
            with get_conn() as conn:
                project = _require_project(conn, project_id)
                source_root = str(project.get("source_root") or "").strip()
                if source_root:
                    root = _validate_source_root(source_root, app.state.allowed_source_roots)
                elif project.get("root_path"):
                    root = Path(project["root_path"]).expanduser().resolve()
        target = root
        if path.strip():
            relative_path = Path(path.strip())
            if relative_path.is_absolute() or ".." in relative_path.parts:
                raise HTTPException(status_code=400, detail="Path escapes workspace root")
            candidate = (root / relative_path).resolve()
            try:
                candidate.relative_to(root)
            except ValueError:
                raise HTTPException(status_code=400, detail="Path escapes workspace root")
            target = candidate
        if not target.exists() or not target.is_dir():
            raise HTTPException(status_code=404, detail="Directory not found")
        depth = max(1, min(int(depth or 1), 4))
        return {
            "root": str(root),
            "path": str(target),
            "relative_path": "" if target == root else str(target.relative_to(root)),
            "depth": depth,
            "entries": _workspace_entries(root, target, depth),
            "items": workspace_tree(app.state.workspace_root),
        }

    @app.get("/api/runs/{run_id}/live")
    def get_run_live_progress(run_id: int):
        with get_conn() as conn:
            row = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
            if row is None:
                raise HTTPException(status_code=404, detail="Run not found")
            run = row_to_dict(row)
            artifact_path = str(run.get("artifact_path") or "")
            if artifact_path:
                _ingest_runtime_events(conn, run_id, Path(artifact_path) / "runtime-events.jsonl", artifact_path)
                _harvest_runtime_tool_events(conn, run_id, artifact_path)
            tool_rows = [
                row_to_dict(event)
                for event in conn.execute(
                    "SELECT * FROM run_events WHERE run_id = ? AND type = 'tool_activity' ORDER BY id",
                    (run_id,),
                )
            ]
            tools_recent = []
            for event in tool_rows[-LIVE_TOOLS_RECENT:]:
                try:
                    payload = json.loads(event.get("payload_json") or "{}")
                except json.JSONDecodeError:
                    payload = {}
                tools_recent.append(
                    {
                        "tool": payload.get("tool") or "tool",
                        "summary": payload.get("summary") or "",
                        "source": payload.get("source") or "",
                    }
                )
            return {
                "run_id": run_id,
                "status": run.get("status"),
                "current_stage": run.get("current_stage"),
                "stage_status": run.get("stage_status"),
                "waiting_for_tokens": bool(run.get("waiting_for_tokens")),
                "stdout_tail": _read_stdout_tail(artifact_path),
                "tool_count": len(tool_rows),
                "tools_recent": tools_recent,
            }

    @app.get("/api/runs/{run_id}/diff")
    def get_run_diff(run_id: int):
        with get_conn() as conn:
            row = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
            if row is None:
                raise HTTPException(status_code=404, detail="Run not found")
            chat_id = row["chat_id"]
            project_row = conn.execute(
                """
                SELECT projects.source_root
                FROM projects JOIN chats ON chats.project_id = projects.id
                WHERE chats.id = ?
                """,
                (chat_id,),
            ).fetchone()
        source_root_raw = str(dict(project_row)["source_root"] or "").strip() if project_row else ""
        if source_root_raw:
            source_root = _validate_source_root(source_root_raw, app.state.allowed_source_roots)
            return _repo_diff_payload(run_id, repo=source_root, scope="project_source_root")
        return _repo_diff_payload(run_id)

    @app.post("/api/runs/{run_id}/undo")
    def undo_run_changes(run_id: int):
        """S4: reverse-apply the run's changes in its project's source root.

        Fail-closed: requires a configured source_root, a recorded base
        commit, and a git repo at that root. Uses `git apply -R` on the diff
        base_commit..HEAD+working-tree, so only the run's own hunks revert.
        """
        with get_conn() as conn:
            run = _require_run_with_artifacts(conn, run_id)
            project_row = conn.execute(
                """
                SELECT projects.source_root
                FROM projects JOIN chats ON chats.project_id = projects.id
                WHERE chats.id = ?
                """,
                (run["chat_id"],),
            ).fetchone()
        source_root_raw = str(dict(project_row)["source_root"] or "").strip() if project_row else ""
        if not source_root_raw:
            raise HTTPException(
                status_code=409,
                detail="Undo requires a configured project source_root",
            )
        source_root = _validate_source_root(source_root_raw, app.state.allowed_source_roots)
        base_commit = str(run.get("base_commit") or "").strip()
        if not base_commit or not re.fullmatch(r"[0-9a-fA-F]{7,64}", base_commit):
            raise HTTPException(status_code=409, detail="Run has no recorded base_commit; undo is unavailable")
        result = _undo_run_patch(source_root, base_commit)
        if result["exit_code"] != 0:
            raise HTTPException(status_code=409, detail=f"Undo failed: {result['stderr'][:300]}")
        return {"run_id": run_id, "undone": True, "source_root": str(source_root), "base_commit": base_commit}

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

    @app.get("/api/runs/{run_id}/events")
    def list_run_events(run_id: int):
        with get_conn() as conn:
            row = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
            if row is None:
                raise HTTPException(status_code=404, detail="Run not found")
            run = row_to_dict(row)
            if run.get("artifact_path"):
                artifact_path = Path(run["artifact_path"])
                _ingest_runtime_events(conn, run_id, artifact_path / "runtime-events.jsonl", str(artifact_path))
                _harvest_runtime_tool_events(conn, run_id, str(artifact_path))
            events = [
                row_to_dict(event)
                for event in conn.execute("SELECT * FROM run_events WHERE run_id = ? ORDER BY id", (run_id,))
            ]
        return {"events": events}



    @app.post("/api/runs/{run_id}/telegram-report", status_code=201)
    def create_run_telegram_report(run_id: int, body: TelegramRunReportCreate):
        with get_conn() as conn:
            run = _require_run_with_artifacts(conn, run_id)
            content = _build_run_telegram_report(conn, run, body.include_artifact_path)
            msg_cur = conn.execute(
                "INSERT INTO messages(chat_id, role, content, metadata_json) VALUES (?, 'report', ?, ?)",
                (run["chat_id"], content, json.dumps({"source": "telegram_report_draft", "run_id": run_id}, ensure_ascii=False)),
            )
            cur = conn.execute(
                """
                INSERT INTO telegram_outbox(kind, status, target_label, external_chat_id, external_thread_id, content, run_id, chat_id, message_id, metadata_json)
                VALUES ('run_report', 'draft', ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    body.target_label,
                    body.external_chat_id,
                    body.external_thread_id,
                    content,
                    run_id,
                    run["chat_id"],
                    msg_cur.lastrowid,
                    json.dumps({"local_only": True, "external_send_blocked": True, "requires_explicit_approval": True}, ensure_ascii=False),
                ),
            )
            _record_run_event(
                conn,
                run_id,
                "telegram_report_drafted",
                {"outbox_id": cur.lastrowid, "message_id": msg_cur.lastrowid, "target_label": body.target_label, "local_only": True},
                run.get("artifact_path") or None,
            )
            return {
                "outbox_item": _telegram_outbox_to_dict(conn.execute("SELECT * FROM telegram_outbox WHERE id = ?", (cur.lastrowid,)).fetchone()),
                "message": row_to_dict(conn.execute("SELECT * FROM messages WHERE id = ?", (msg_cur.lastrowid,)).fetchone()),
                "external_send": "blocked_until_explicit_approval",
            }

    @app.get("/api/runs/{run_id}/stages")
    def get_run_stages(run_id: int):
        with get_conn() as conn:
            run = _require_run_with_artifacts(conn, run_id)
        return {
            "run": run,
            "stages": _stage_progress(run),
            "needs_attention": bool(run.get("needs_attention")),
            "attention_reason": str(run.get("attention_reason") or ""),
        }

    @app.get("/api/runs/needs-attention")
    def runs_needing_attention(limit: int = 20):
        """Runs that finished but genuinely need Filip: failing tests, errors,
        or external actions. Distinguishes 'waiting for you' from 'done'."""
        with get_conn() as conn:
            rows = conn.execute(
                """SELECT id, chat_id, status, current_stage, prompt, attention_reason, started_at
                   FROM runs
                   WHERE needs_attention = 1 AND status NOT IN ('approved', 'completed')
                   ORDER BY id DESC LIMIT ?""",
                (max(1, min(limit, 100)),),
            ).fetchall()
        runs = [row_to_dict(row) for row in rows]
        return {"count": len(runs), "runs": runs}

    @app.get("/api/runs/{run_id}/terminal")
    def get_run_terminal(run_id: int, lines: int = 200):
        """Tail the runtime stdout + stderr logs.

        Deliberately bounded: the panel shows the newest N lines only, because
        dumping a full log is what makes a console unusable. Secrets are scrubbed
        since this is rendered straight into the UI.
        """
        with get_conn() as conn:
            row = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
            if row is None:
                raise HTTPException(status_code=404, detail="Run not found")
            run = row_to_dict(row)

        limit = max(1, min(int(lines or 200), 1000))
        artifact_path = str(run.get("artifact_path") or "")
        log_path = Path(artifact_path) / "runtime-stdout.log" if artifact_path else None
        err_path = Path(artifact_path) / "runtime-stderr.log" if artifact_path else None

        if log_path is None or not log_path.exists() or not log_path.is_file():
            return {
                "output": "",
                "line_count": 0,
                "truncated": False,
                "total_lines": 0,
                "status": run.get("status"),
                "stderr_tail": "",
                "stderr_lines": 0,
            }
        try:
            with log_path.open("r", encoding="utf-8", errors="replace") as handle:
                all_lines = handle.readlines()
        except OSError as exc:
            logger.warning("terminal tail failed for run %s: %s", run_id, exc)
            return {"output": "", "line_count": 0, "truncated": False, "total_lines": 0, "status": run.get("status"), "stderr_tail": "", "stderr_lines": 0}

        tail = all_lines[-limit:]
        rendered = "".join(line[:2000] for line in tail)

        # Read stderr tail if available
        stderr_tail = ""
        stderr_lines = 0
        if err_path and err_path.exists() and err_path.is_file():
            try:
                with err_path.open("r", encoding="utf-8", errors="replace") as handle:
                    err_all = handle.readlines()
                err_tail = err_all[-50:]  # stderr is usually shorter
                stderr_tail = "".join(line[:2000] for line in err_tail)
                stderr_lines = len(err_tail)
            except OSError:
                stderr_tail = ""

        return {
            "output": _scrub_secrets(rendered),
            "line_count": len(tail),
            "truncated": len(all_lines) > len(tail),
            "total_lines": len(all_lines),
            "status": run.get("status"),
            "stderr_tail": _scrub_secrets(stderr_tail),
            "stderr_lines": stderr_lines,
        }

    @app.post("/api/runs/{run_id}/advance-stage")
    def advance_stage(run_id: int, body: StageAdvanceRequest = StageAdvanceRequest()):
        with get_conn() as conn:
            run = _require_run_with_artifacts(conn, run_id)
            current_stage = _validated_stage(run.get("current_stage") or "input")
            current_index = STAGE_SEQUENCE.index(current_stage)
            if current_index == len(STAGE_SEQUENCE) - 1:
                conn.execute(
                    "UPDATE runs SET status = ?, stage_status = ?, finished_at = COALESCE(finished_at, CURRENT_TIMESTAMP) WHERE id = ?",
                    ("completed", "completed", run_id),
                )
                _record_run_event(conn, run_id, "run_finalized", {"stage": current_stage, "note": body.note}, run["artifact_path"])
            else:
                next_stage = STAGE_SEQUENCE[current_index + 1]
                next_status = "review" if next_stage == "review" else "running"
                conn.execute(
                    "UPDATE runs SET status = ?, current_stage = ?, stage_status = ? WHERE id = ?",
                    (next_status, next_stage, "active", run_id),
                )
                _record_run_event(
                    conn,
                    run_id,
                    "stage_advanced",
                    {"from": current_stage, "to": next_stage, "note": body.note},
                    run["artifact_path"],
                )
                _record_run_event(
                    conn,
                    run_id,
                    "stage_started",
                    {"stage": next_stage, "label": STAGE_LABELS[next_stage]},
                    run["artifact_path"],
                )
            row = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
            updated = row_to_dict(row)
            return {"run": updated, "stages": _stage_progress(updated)}

    @app.post("/api/runs/{run_id}/summary", status_code=201)
    def create_run_summary(run_id: int, body: RunSummaryCreate):
        with get_conn() as conn:
            run = _require_run_with_artifacts(conn, run_id)
            chat = conn.execute("SELECT project_id FROM chats WHERE id = ?", (run["chat_id"],)).fetchone()
            if chat is None:
                raise HTTPException(status_code=404, detail="Chat not found")
            created, was_update = create_or_update_run_summary(
                conn,
                run_id=run_id,
                project_id=chat["project_id"],
                summary=body.summary or "",
                changes=body.changes or "",
                tests=body.tests or "",
                next_actions=(body.next_actions or ""),
            )
            if was_update:
                from fastapi import Response
                return Response(status_code=200, content=RunSummaryResponse(**created).model_dump_json(), media_type="application/json")
            return RunSummaryResponse(**created)

    @app.get("/api/runs/{run_id}/summary")
    def read_run_summary(run_id: int):
        with get_conn() as conn:
            _require_run_with_artifacts(conn, run_id)
            summary = get_run_summary(conn, run_id)
            if summary is None:
                raise HTTPException(status_code=404, detail="No summary for this run")
            return RunSummaryResponse(**summary)

    @app.get("/api/projects/{project_id}/run-summaries")
    def list_run_summaries(project_id: int):
        with get_conn() as conn:
            _require_project(conn, project_id)
            summaries = list_run_summaries_by_project(conn, project_id)
            return [RunSummaryResponse(**s) for s in summaries]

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

    @app.get("/api/runs/{run_id}/artifacts")
    def get_run_artifacts(run_id: int):
        with get_conn() as conn:
            run = _require_run_with_artifacts(conn, run_id)
        return {"artifacts": list_artifacts(run["artifact_path"])}

    @app.get("/api/runs/{run_id}/artifact-versions/{artifact_name:path}")
    def get_artifact_versions(run_id: int, artifact_name: str, version: str | None = None):
        with get_conn() as conn:
            run = _require_run_with_artifacts(conn, run_id)
        if artifact_name not in WRITABLE_ARTIFACTS:
            raise HTTPException(status_code=403, detail="Artifact is not versioned")
        if version:
            path = _safe_artifact_version_path(run["artifact_path"], artifact_name, version)
            if not path.exists() or not path.is_file():
                raise HTTPException(status_code=404, detail="Artifact version not found")
            return {"artifact": artifact_name, "version": version, "content": path.read_text(encoding="utf-8")}
        try:
            return {"artifact": artifact_name, "versions": list_artifact_versions(run["artifact_path"], artifact_name)}
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/runs/{run_id}/artifacts/{artifact_name:path}")
    def read_run_artifact(run_id: int, artifact_name: str):
        with get_conn() as conn:
            run = _require_run_with_artifacts(conn, run_id)
        path = _safe_artifact_path(run["artifact_path"], artifact_name)
        if not path.exists() or not path.is_file():
            raise HTTPException(status_code=404, detail="Artifact not found")
        return {"name": path.name, "content": path.read_text(encoding="utf-8")}

    @app.put("/api/runs/{run_id}/artifacts/{artifact_name:path}")
    def update_run_artifact(run_id: int, artifact_name: str, body: ArtifactUpdate):
        with get_conn() as conn:
            run = _require_run_with_artifacts(conn, run_id)
            if artifact_name not in WRITABLE_ARTIFACTS:
                raise HTTPException(status_code=403, detail="Artifact is read-only")
            path = _safe_artifact_path(run["artifact_path"], artifact_name)
            if not path.exists() or not path.is_file():
                raise HTTPException(status_code=404, detail="Artifact not found")
            try:
                version = save_artifact_version(run["artifact_path"], artifact_name)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
            path.write_text(body.content, encoding="utf-8")
            _record_run_event(
                conn,
                run_id,
                "artifact_updated",
                {"name": path.name, "size": path.stat().st_size, "version_saved": version["id"]},
                run["artifact_path"],
            )
        return {"name": path.name, "size": path.stat().st_size, "version_saved": version}

    @app.post("/api/runs/{run_id}/approve")
    def approve_run(run_id: int, body: StageAdvanceRequest = StageAdvanceRequest()):
        with get_conn() as conn:
            run = _require_run_with_artifacts(conn, run_id)
            updates = {"status": "approved"}
            if run.get("current_stage") == "review":
                updates["current_stage"] = "final_output"
                updates["stage_status"] = "active"
                conn.execute(
                    "UPDATE runs SET status = ?, current_stage = ?, stage_status = ? WHERE id = ?",
                    (updates["status"], updates["current_stage"], updates["stage_status"], run_id),
                )
                _record_run_event(
                    conn,
                    run_id,
                    "stage_advanced",
                    {"from": "review", "to": "final_output", "note": body.note or "approved"},
                    run["artifact_path"],
                )
                _record_run_event(
                    conn,
                    run_id,
                    "stage_started",
                    {"stage": "final_output", "label": STAGE_LABELS["final_output"]},
                    run["artifact_path"],
                )
            else:
                conn.execute("UPDATE runs SET status = ? WHERE id = ?", ("approved", run_id))
            _record_run_event(conn, run_id, "approved", {"note": body.note}, run["artifact_path"])
            row = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
            return row_to_dict(row)

    @app.post("/api/runs/{run_id}/rerun-stage")
    def rerun_stage(run_id: int, body: RerunStageRequest):
        with get_conn() as conn:
            run = _require_run_with_artifacts(conn, run_id)
            conn.execute(
                "UPDATE runs SET status = ?, current_stage = ?, stage_status = ?, error = NULL, finished_at = NULL WHERE id = ?",
                ("queued", body.stage, "active", run_id),
            )
            _record_run_event(
                conn,
                run_id,
                "rerun_stage_requested",
                {"stage": body.stage, "reason": body.reason},
                run["artifact_path"],
            )
            row = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
            return row_to_dict(row)

    @app.post("/api/runs/{run_id}/runtime/start")
    def start_runtime(run_id: int, body: RuntimeStartRequest = RuntimeStartRequest()):
        with get_conn() as conn:
            run = _require_run_with_artifacts(conn, run_id)
            result = _start_runtime_bridge_background(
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
            row = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
            updated = row_to_dict(row)
            return JSONResponse(status_code=202, content={"run": updated, "runtime": result, "stages": _stage_progress(updated)})

    @app.get("/api/runs/{run_id}/token-refresh")
    def get_token_refresh_status(run_id: int):
        with get_conn() as conn:
            _require_run_with_artifacts(conn, run_id)
            row = conn.execute(
                "SELECT waiting_for_tokens, token_refresh_at, token_refresh_seconds FROM runs WHERE id = ?",
                (run_id,),
            ).fetchone()
            if row is None:
                raise HTTPException(status_code=404, detail="Run not found")
            waiting = bool(row["waiting_for_tokens"])
            refresh_at = row["token_refresh_at"]
            refresh_seconds = row["token_refresh_seconds"] or 0
            seconds_remaining = 0
            if waiting and refresh_at:
                from datetime import datetime, timezone
                try:
                    refresh_dt = datetime.fromisoformat(refresh_at)
                    delta = (refresh_dt - datetime.now(timezone.utc)).total_seconds()
                    seconds_remaining = max(0, int(delta))
                except (TypeError, ValueError):
                    seconds_remaining = 0
            return RunTokenRefreshResponse(
                run_id=run_id,
                waiting_for_tokens=waiting,
                token_refresh_at=refresh_at,
                token_refresh_seconds=refresh_seconds,
                seconds_remaining=seconds_remaining,
                auto_resume_enabled=bool(os.getenv("HELM_TOKEN_AUTO_RESUME", "0") not in {"0", "false", "False", "", "off"}),
            )

    @app.post("/api/runs/{run_id}/token-refresh/retry")
    def retry_after_token_refresh(run_id: int, body: RuntimeStartRequest = RuntimeStartRequest()):
        with get_conn() as conn:
            run = _require_run_with_artifacts(conn, run_id)
            status = str(run.get("status") or "").lower()
            if status != "waiting_for_tokens":
                raise HTTPException(status_code=409, detail="Run is not waiting for token refresh")
            result = _start_runtime_bridge_background(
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
            row = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
            updated = row_to_dict(row)
            return JSONResponse(status_code=202, content={"run": updated, "runtime": result, "stages": _stage_progress(updated)})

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








def _validate_iso_date(value: str) -> str:
    from datetime import date

    try:
        date.fromisoformat(value or "")
    except ValueError:
        raise HTTPException(status_code=400, detail="Date must use YYYY-MM-DD")
    return value


def _reject_null_fields(fields: dict, names: set[str]) -> None:
    null_fields = sorted(name for name in names if name in fields and fields[name] is None)
    if null_fields:
        raise HTTPException(status_code=400, detail=f"Fields cannot be null: {', '.join(null_fields)}")


def _require_goal_vision(conn, vision_id: int) -> dict:
    row = conn.execute("SELECT * FROM goal_visions WHERE id = ?", (vision_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Goal vision not found")
    return row_to_dict(row)


def _require_project_goal(conn, goal_id: int) -> dict:
    row = conn.execute("SELECT * FROM project_goals WHERE id = ?", (goal_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Project goal not found")
    return row_to_dict(row)


def _validate_project_goal_links(conn, project_id: int, vision_id: int | None, parent_goal_id: int | None, goal_id: int | None = None) -> None:
    if vision_id is not None:
        _require_goal_vision(conn, vision_id)
    if parent_goal_id is not None:
        if goal_id is not None and parent_goal_id == goal_id:
            raise HTTPException(status_code=400, detail="Goal cannot be its own parent")
        parent = _require_project_goal(conn, parent_goal_id)
        if parent["project_id"] != project_id:
            raise HTTPException(status_code=400, detail="Parent goal must belong to the same project")
        if goal_id is not None:
            seen = {goal_id}
            current_parent = parent
            while current_parent.get("parent_goal_id") is not None:
                next_parent_id = current_parent["parent_goal_id"]
                if next_parent_id in seen:
                    raise HTTPException(status_code=400, detail="Goal parent cycle is not allowed")
                seen.add(next_parent_id)
                current_parent = _require_project_goal(conn, next_parent_id)
                if current_parent["project_id"] != project_id:
                    raise HTTPException(status_code=400, detail="Parent goal chain must belong to the same project")




def _get_or_create_daily_plan(conn, date: str) -> dict:
    row = conn.execute("SELECT * FROM daily_plans WHERE date = ?", (date,)).fetchone()
    if row is None:
        cur = conn.execute("INSERT INTO daily_plans(date) VALUES (?)", (date,))
        row = conn.execute("SELECT * FROM daily_plans WHERE id = ?", (cur.lastrowid,)).fetchone()
    return row_to_dict(row)


def _validate_daily_plan_links(conn, goal_id: int | None, everyday_item_id: int | None) -> None:
    if goal_id is not None:
        _require_project_goal(conn, goal_id)
    if everyday_item_id is not None:
        row = conn.execute("SELECT id FROM everyday_items WHERE id = ?", (everyday_item_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Everyday item not found")










TELEGRAM_INBOX_STATUSES = {"new", "triaged", "captured", "routed", "archived"}
TELEGRAM_OUTBOX_STATUSES = {"draft", "ready", "cancelled", "archived"}








def _require_telegram_inbox(conn, inbox_id: int) -> dict:
    row = conn.execute("SELECT * FROM telegram_inbox WHERE id = ?", (inbox_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Telegram inbox item not found")
    return row_to_dict(row)


def _require_telegram_outbox(conn, outbox_id: int) -> dict:
    row = conn.execute("SELECT * FROM telegram_outbox WHERE id = ?", (outbox_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Telegram outbox item not found")
    return row_to_dict(row)






def _require_memory_item(conn, memory_id: int) -> dict:
    row = conn.execute("SELECT * FROM memory_items WHERE id = ?", (memory_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Memory item not found")
    return row_to_dict(row)


def _validate_memory_links(conn, project_id: int | None, chat_id: int | None) -> None:
    project = _require_project(conn, project_id) if project_id is not None else None
    chat = _require_chat(conn, chat_id) if chat_id is not None else None
    if project is not None and chat is not None and chat["project_id"] != project["id"]:
        raise HTTPException(status_code=400, detail="Chat must belong to selected project")






def _require_team_workflow(conn, workflow_id: int) -> dict:
    row = conn.execute("SELECT * FROM team_workflows WHERE id = ?", (workflow_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Team workflow not found")
    return row_to_dict(row)


def _require_team_workflow_step(conn, workflow_id: int, step_id: int) -> dict:
    row = conn.execute("SELECT * FROM team_workflow_steps WHERE id = ? AND workflow_id = ?", (step_id, workflow_id)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Team workflow step not found")
    return row_to_dict(row)


def _build_run_telegram_report(conn, run: dict, include_artifact_path: bool = True) -> str:
    events = [
        row_to_dict(row)
        for row in conn.execute("SELECT * FROM run_events WHERE run_id = ? ORDER BY id DESC LIMIT 5", (run["id"],))
    ]
    prompt = (run.get("prompt") or "").strip()
    if len(prompt) > 140:
        prompt = prompt[:137] + "..."
    lines = [
        "🧭 Helm run report",
        f"Run: #{run['id']}",
        f"Status: {run.get('status') or '-'} · Stage: {run.get('current_stage') or '-'} / {run.get('stage_status') or '-'}",
    ]
    if prompt:
        lines.append(f"Prompt: {prompt}")
    if run.get("error"):
        lines.append(f"Error: {run['error']}")
    if include_artifact_path and run.get("artifact_path"):
        lines.append(f"Artifacts: {run['artifact_path']}")
    if events:
        lines.append("Latest events:")
        for event in reversed(events):
            lines.append(f"- {event['type']}")
    lines.extend(["", "Local draft only — external Telegram send requires explicit approval."])
    return "\n".join(lines)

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


def _require_project(conn, project_id: int) -> dict:
    row = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return row_to_dict(row)






def _validate_project_file_path(project: dict, path: str, kind: str) -> str:
    if kind == "url":
        if path.startswith(("http://", "https://")):
            return path
        raise HTTPException(status_code=400, detail="Invalid project URL")
    if not path or Path(path).is_absolute() or ".." in Path(path).parts:
        raise HTTPException(status_code=400, detail="Invalid project file path")
    root = Path(project["root_path"]).expanduser().resolve()
    candidate = (root / path).resolve()
    if candidate != root and root not in candidate.parents:
        raise HTTPException(status_code=400, detail="Invalid project file path")
    return candidate.relative_to(root).as_posix()
















































def _require_run_with_artifacts(conn, run_id: int) -> dict:
    row = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Run not found")
    run = row_to_dict(row)
    if not run.get("artifact_path"):
        raise HTTPException(status_code=404, detail="Run artifacts not found")
    return run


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


def _validated_stage(stage: str) -> str:
    if stage not in STAGE_SEQUENCE:
        raise HTTPException(status_code=400, detail="Invalid stage")
    return stage



















# Signals that a run touched the outside world. Filip's standing rule is that
# external actions always need explicit approval, so these never auto-complete.












# Values under these keys routinely carry secrets (API keys in shell commands,
# tokens in URLs, PII in prompts). Summaries are persisted and served over the
# events/live APIs, so redact rather than truncate.
LIVE_TOOLS_RECENT = 12
LIVE_STDOUT_TAIL_BYTES = 8000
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


def _read_stdout_tail(artifact_path: str) -> str:
    """Return the tail of live runtime stdout, or the finished output.md fallback."""
    if not artifact_path:
        return ""
    base = Path(artifact_path)
    for name in ("runtime-stdout.log", "output.md"):
        candidate = base / name
        if not candidate.exists() or not candidate.is_file():
            continue
        try:
            size = candidate.stat().st_size
            with candidate.open("r", encoding="utf-8", errors="replace") as handle:
                if size > LIVE_STDOUT_TAIL_BYTES:
                    handle.seek(size - LIVE_STDOUT_TAIL_BYTES)
                    handle.readline()
                return handle.read()
        except OSError:
            continue
    return ""















def _stage_progress(run: dict) -> list[dict[str, str]]:
    current_stage = run.get("current_stage") or "input"
    if current_stage not in STAGE_SEQUENCE:
        current_stage = "input"
    current_index = STAGE_SEQUENCE.index(current_stage)
    run_completed = str(run.get("status") or "").lower() == "completed" or run.get("stage_status") == "completed"
    stages = []
    for index, stage in enumerate(STAGE_SEQUENCE):
        if run_completed or index < current_index:
            status = "completed"
        elif index == current_index:
            status = run.get("stage_status") or "active"
        else:
            status = "pending"
        stages.append({"name": stage, "label": STAGE_LABELS[stage], "status": status})
    return stages












def _safe_artifact_path(artifact_path: str, artifact_name: str) -> Path:
    try:
        return resolve_artifact(artifact_path, artifact_name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def _safe_artifact_version_path(artifact_path: str, artifact_name: str, version_name: str) -> Path:
    try:
        return resolve_artifact_version(artifact_path, artifact_name, version_name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc




def _unique_project_slug(conn, name: str) -> str:
    base = slugify(name) or "project"
    slug = base
    suffix = 2
    while conn.execute("SELECT id FROM projects WHERE slug = ?", (slug,)).fetchone() is not None:
        slug = f"{base}-{suffix}"
        suffix += 1
    return slug


app = create_app()
