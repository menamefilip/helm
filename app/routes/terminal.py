"""Interactive terminal routes for source-root projects (roadmap P1.8).

Fail-closed gate mirrors the runtime start path: a session exists only when
the project's source root is allow-listed and the Docker sandbox is verified.
Commands execute inside the sandbox image (network off, source root mounted
rw at /workspace), never on the host.
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request, WebSocket, WebSocketDisconnect

from ..db import connect
from ..source_sandbox import (
    _source_root_sandbox_is_ready,
    _validate_source_root,
)
from ..terminal_session import MANAGER
from .projects import _require_project

router = APIRouter()


def _require_session_source_root(request: Request, project_id: int) -> str:
    """Resolve + gate the project source root; returns the absolute path."""
    with connect(request.app.state.db_path) as conn:
        project = _require_project(conn, project_id)
    raw = str(project.get("source_root") or "").strip()
    if not raw:
        raise HTTPException(status_code=409, detail="Project has no source root; terminal requires one")
    resolved = _validate_source_root(raw, request.app.state.allowed_source_roots)
    ready = getattr(request.app.state, "source_root_sandbox_ready", None)
    profile = getattr(request.app.state, "source_root_sandbox_profile", "")
    image = getattr(request.app.state, "source_root_sandbox_image", "")
    if ready is None:
        ready = _source_root_sandbox_is_ready(profile, image)
    if not ready:
        raise HTTPException(
            status_code=409,
            detail="Terminal is blocked for source-root projects until the configured Docker sandbox is verified",
        )
    return str(resolved)


@router.post("/api/projects/{project_id}/terminal/sessions", status_code=201)
def start_terminal_session(project_id: int, request: Request):
    source_root = _require_session_source_root(request, project_id)
    from pathlib import Path

    session = MANAGER.start(project_id, Path(source_root))
    return {
        "session_id": session.id,
        "project_id": project_id,
        "cwd": source_root,
        "buffer_cursor": session.cursor,
    }


@router.post("/api/terminal/sessions/{session_id}/stop")
def stop_terminal_session(session_id: str):
    if not MANAGER.stop(session_id):
        raise HTTPException(status_code=404, detail="Terminal session not found")
    return {"stopped": True}


@router.websocket("/api/terminal/sessions/{session_id}")
async def terminal_socket(websocket: WebSocket, session_id: str):
    session = MANAGER.get(session_id)
    if session is None:
        await websocket.close(code=4404)
        return
    await websocket.accept()
    # Replay what we have (bounded ring buffer), telling the client the cursor.
    snapshot, cursor = session.snapshot(0)
    await websocket.send_json({"type": "sync", "cursor": cursor, "data": snapshot.decode("utf-8", errors="replace")})

    listener_queue: list[bytes] = []

    def on_output(chunk: bytes) -> None:
        listener_queue.append(chunk)

    session.subscribe(on_output)

    async def pump_output() -> None:
        import asyncio

        while session.alive:
            await asyncio.sleep(0.05)
            if listener_queue:
                chunk = b"".join(listener_queue)
                listener_queue.clear()
                await websocket.send_json(
                    {"type": "out", "data": chunk.decode("utf-8", errors="replace")}
                )

    import asyncio

    pump = asyncio.create_task(pump_output())
    try:
        while True:
            message = await websocket.receive_text()
            if message == "\x03":  # Ctrl-C: interrupt foreground process
                session.write("\x03")
                continue
            if not session.write(message):
                await websocket.send_json({"type": "exit"})
                break
    except WebSocketDisconnect:
        pass
    finally:
        session.unsubscribe(on_output)
        pump.cancel()
