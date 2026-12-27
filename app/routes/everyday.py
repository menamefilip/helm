"""Everyday workspace routes. Extracted mechanically from app.main create_app.

No behaviour change: routes, payloads and error details are identical.
Connection access goes through app.state.db_path (set by create_app)."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from ..db import connect, row_to_dict
from ..payloads import (
    _EVERYDAY_SELECT,
    _everyday_item_to_dict,
    _everyday_payload,
    _require_project_goal,
)
from .projects import _require_project
from ..schemas import (
    EverydayItemCreate,
    EverydayItemUpdate,
)


router = APIRouter()


@router.get("/api/everyday")
def everyday_workspace(request: Request):
    with connect(request.app.state.db_path) as conn:
        return _everyday_payload(conn)

@router.post("/api/everyday/items", status_code=201)
def create_everyday_item(body: EverydayItemCreate, request: Request):
    with connect(request.app.state.db_path) as conn:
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

@router.patch("/api/everyday/items/{item_id}")
def update_everyday_item(item_id: int, body: EverydayItemUpdate, request: Request):
    fields = {key: value for key, value in body.model_dump(exclude_unset=True).items()}
    if not fields:
        raise HTTPException(status_code=400, detail="No item updates provided")
    with connect(request.app.state.db_path) as conn:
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
