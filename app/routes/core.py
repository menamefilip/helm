"""Core web routes: static shell, SSE stream, state, context payloads, browse.

Extracted mechanically from app.main create_app.
No behaviour change: routes, payloads and error details are identical.
Connection access goes through app.state.db_path (set by create_app)."""
from __future__ import annotations

import json
import asyncio
from datetime import date as dt_date
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, StreamingResponse

from ..db import connect, row_to_dict
from ..payloads import _validate_iso_date
from ..context_packet import _context_meter_payload, _context_packet_payload
from ..sse import sse_broadcaster
from .projects import _require_chat, _require_project

# Deferred import inside create_app: app.main is fully loaded when routes load.
from ..main import SHARED_UI, SHARED_UI_SCRIPT, SHARED_UI_STYLES


router = APIRouter()


@router.get("/")
def index(request: Request):
    if SHARED_UI.exists():
        return FileResponse(SHARED_UI, headers=_NO_CACHE)
    return {"service": "helm-api", "ui": "not_found"}

# No-cache: browsers heuristic-cache FileResponse (no validators), so a stale
# app.js paired with a fresh index.html ships a page whose controls have no
# handlers (silent dead buttons). Force revalidation on every UI asset.
_NO_CACHE = {"Cache-Control": "no-cache, must-revalidate"}

@router.get("/styles.css")
def shared_ui_styles(request: Request):
    if SHARED_UI_STYLES.exists():
        return FileResponse(SHARED_UI_STYLES, media_type="text/css", headers=_NO_CACHE)
    raise HTTPException(status_code=404, detail="Shared UI stylesheet not found")

@router.get("/app.js")
def shared_ui_script(request: Request):
    if SHARED_UI_SCRIPT.exists():
        return FileResponse(SHARED_UI_SCRIPT, media_type="application/javascript", headers=_NO_CACHE)
    raise HTTPException(status_code=404, detail="Shared UI script not found")


@router.get("/api/events/stream")
def events_stream(request: Request):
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

@router.get("/api/state")
def state(request: Request, mode: str | None = None):
    with connect(request.app.state.db_path) as conn:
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


@router.get("/api/chats/{chat_id}/context-meter")
def chat_context_meter(chat_id: int, request: Request):
    with connect(request.app.state.db_path) as conn:
        chat = _require_chat(conn, chat_id)
        project = _require_project(conn, chat["project_id"])
        return _context_meter_payload(conn, chat_id, project)

@router.get("/api/chats/{chat_id}/context-packet")
def chat_context_packet(request: Request, 
    chat_id: int,
    max_chars: int = 12000,
    include_recent_messages: bool = True,
    include_runs: bool = True,
    date: str | None = None,
):
    packet_date = _validate_iso_date(date) if date else dt_date.today().isoformat()
    with connect(request.app.state.db_path) as conn:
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


@router.get("/api/browse")
def browse_directory(request: Request, path: str | None = None):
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
