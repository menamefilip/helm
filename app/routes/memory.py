"""Memory item routes. Extracted mechanically from app.main create_app.

No behaviour change: routes, payloads and error details are identical.
Connection access goes through app.state.db_path (set by create_app)."""
from __future__ import annotations

import json
from fastapi import APIRouter, HTTPException, Request

from ..db import connect, row_to_dict
from ..payloads import _memory_item_to_dict, _reject_null_fields
from ..schemas import (
    MemoryItemCreate,
    MemoryItemUpdate,
)
from .projects import _require_chat, _require_project


router = APIRouter()


@router.get("/api/memory")
def list_memory(request: Request, project_id: int | None = None, chat_id: int | None = None, kind: str | None = None, status: str = "active"):
    if status not in {"active", "archived", "superseded", "all"}:
        raise HTTPException(status_code=400, detail="Invalid memory status")
    with connect(request.app.state.db_path) as conn:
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

@router.post("/api/memory", status_code=201)
def create_memory_item(body: MemoryItemCreate, request: Request):
    with connect(request.app.state.db_path) as conn:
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

@router.patch("/api/memory/{memory_id}")
def update_memory_item(memory_id: int, body: MemoryItemUpdate, request: Request):
    fields = {key: value for key, value in body.model_dump(exclude_unset=True).items()}
    _reject_null_fields(fields, {"content", "scope", "kind", "source", "confidence", "status"})
    if not fields:
        raise HTTPException(status_code=400, detail="No memory updates provided")
    metadata = fields.pop("metadata", None) if "metadata" in fields else None
    with connect(request.app.state.db_path) as conn:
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


