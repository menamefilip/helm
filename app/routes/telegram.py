"""Telegram sync/inbox/outbox routes. Extracted mechanically from app.main create_app.

No behaviour change: routes, payloads and error details are identical.
Connection access goes through app.state.db_path (set by create_app)."""
from __future__ import annotations

import json
import sqlite3

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse

from ..db import connect, row_to_dict
from ..payloads import (
    _EVERYDAY_SELECT,
    _everyday_item_to_dict,
    _reject_null_fields,
    _require_project_goal,
    _set_app_setting,
    _telegram_inbox_to_dict,
    _telegram_outbox_to_dict,
    _telegram_sync_payload,
)
from ..schemas import (
    TelegramCaptureRequest,
    TelegramInboxCreate,
    TelegramInboxUpdate,
    TelegramOutboxCreate,
    TelegramOutboxUpdate,
    TelegramSyncSettingsUpdate,
)
from .projects import _require_chat, _require_project, _require_run_with_artifacts


router = APIRouter()


@router.get("/api/telegram/sync")
def telegram_sync_snapshot(request: Request):
    with connect(request.app.state.db_path) as conn:
        return _telegram_sync_payload(conn)

@router.patch("/api/telegram/sync/settings")
def update_telegram_sync_settings(body: TelegramSyncSettingsUpdate, request: Request):
    fields = body.model_dump(exclude_unset=True)
    if not fields:
        raise HTTPException(status_code=400, detail="No Telegram sync settings provided")
    with connect(request.app.state.db_path) as conn:
        if body.auto_sync_enabled is not None:
            _set_app_setting(conn, "telegram_auto_sync_enabled", "1" if body.auto_sync_enabled else "0")
        if body.sync_interval_seconds is not None:
            _set_app_setting(conn, "telegram_sync_interval_seconds", str(body.sync_interval_seconds))
        _set_app_setting(conn, "telegram_read_allowed", "1")
        _set_app_setting(conn, "telegram_auto_send_allowed", "0")
        return _telegram_sync_payload(conn)

@router.get("/api/telegram/inbox")
def list_telegram_inbox(request: Request, status: str | None = None):
    if status and status not in {"new", "triaged", "captured", "routed", "archived"}:
        raise HTTPException(status_code=400, detail="Invalid Telegram inbox status")
    with connect(request.app.state.db_path) as conn:
        query = "SELECT * FROM telegram_inbox"
        params: tuple[str, ...] = ()
        if status:
            query += " WHERE status = ?"
            params = (status,)
        query += " ORDER BY id DESC LIMIT 50"
        return {"items": [_telegram_inbox_to_dict(row) for row in conn.execute(query, params)]}

@router.post("/api/telegram/inbox", status_code=201)
def create_telegram_inbox_item(body: TelegramInboxCreate, request: Request):
    with connect(request.app.state.db_path) as conn:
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

@router.patch("/api/telegram/inbox/{inbox_id}")
def update_telegram_inbox_item(inbox_id: int, body: TelegramInboxUpdate, request: Request):
    fields = {key: value for key, value in body.model_dump(exclude_unset=True).items()}
    _reject_null_fields(fields, {"status"})
    if not fields:
        raise HTTPException(status_code=400, detail="No Telegram inbox updates provided")
    with connect(request.app.state.db_path) as conn:
        _require_telegram_inbox(conn, inbox_id)
        if "chat_id" in fields and fields["chat_id"] is not None:
            _require_chat(conn, fields["chat_id"])
        assignments = ", ".join(f"{key} = ?" for key in fields) + ", updated_at = CURRENT_TIMESTAMP"
        conn.execute(f"UPDATE telegram_inbox SET {assignments} WHERE id = ?", (*fields.values(), inbox_id))
        return _telegram_inbox_to_dict(conn.execute("SELECT * FROM telegram_inbox WHERE id = ?", (inbox_id,)).fetchone())

@router.post("/api/telegram/inbox/{inbox_id}/capture", status_code=201)
def capture_telegram_inbox_item(inbox_id: int, body: TelegramCaptureRequest, request: Request):
    with connect(request.app.state.db_path) as conn:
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

@router.get("/api/telegram/outbox")
def list_telegram_outbox(request: Request, status: str | None = None):
    if status and status not in {"draft", "ready", "cancelled", "archived"}:
        raise HTTPException(status_code=400, detail="Invalid Telegram outbox status")
    with connect(request.app.state.db_path) as conn:
        query = "SELECT * FROM telegram_outbox"
        params: tuple[str, ...] = ()
        if status:
            query += " WHERE status = ?"
            params = (status,)
        query += " ORDER BY id DESC LIMIT 50"
        return {"items": [_telegram_outbox_to_dict(row) for row in conn.execute(query, params)]}

@router.post("/api/telegram/outbox", status_code=201)
def create_telegram_outbox_draft(body: TelegramOutboxCreate, request: Request):
    with connect(request.app.state.db_path) as conn:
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

@router.patch("/api/telegram/outbox/{outbox_id}")
def update_telegram_outbox_draft(outbox_id: int, body: TelegramOutboxUpdate, request: Request):
    fields = {key: value for key, value in body.model_dump(exclude_unset=True).items()}
    _reject_null_fields(fields, {"content", "status", "target_label"})
    if not fields:
        raise HTTPException(status_code=400, detail="No Telegram outbox updates provided")
    with connect(request.app.state.db_path) as conn:
        _require_telegram_outbox(conn, outbox_id)
        assignments = ", ".join(f"{key} = ?" for key in fields) + ", updated_at = CURRENT_TIMESTAMP"
        conn.execute(f"UPDATE telegram_outbox SET {assignments} WHERE id = ?", (*fields.values(), outbox_id))
        return _telegram_outbox_to_dict(conn.execute("SELECT * FROM telegram_outbox WHERE id = ?", (outbox_id,)).fetchone())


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


