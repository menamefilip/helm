"""Goal routes: visions + daily plan. Extracted mechanically from app.main create_app.

No behaviour change: routes, payloads and error details are identical.
Connection access goes through app.state.db_path (set by create_app)."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from ..db import connect, row_to_dict
from ..payloads import (
    _DAILY_PLAN_ITEM_SELECT,
    _daily_plan_item_to_dict,
    _daily_plan_payload,
    _get_or_create_daily_plan,
    _reject_null_fields,
    _require_goal_vision,
    _validate_daily_plan_links,
    _validate_iso_date,
)
from ..schemas import (
    DailyPlanItemCreate,
    DailyPlanItemUpdate,
    DailyPlanUpdate,
    GoalVisionCreate,
    GoalVisionUpdate,
)

router = APIRouter()


@router.get("/api/goals/visions")
def list_goal_visions(request: Request):
    with connect(request.app.state.db_path) as conn:
        return {"visions": [row_to_dict(row) for row in conn.execute("SELECT * FROM goal_visions ORDER BY id")]}

@router.post("/api/goals/visions", status_code=201)
def create_goal_vision(body: GoalVisionCreate, request: Request):
    with connect(request.app.state.db_path) as conn:
        cur = conn.execute(
            "INSERT INTO goal_visions(title, body, status) VALUES (?, ?, ?)",
            (body.title.strip(), body.body, body.status),
        )
        return row_to_dict(conn.execute("SELECT * FROM goal_visions WHERE id = ?", (cur.lastrowid,)).fetchone())

@router.patch("/api/goals/visions/{vision_id}")
def update_goal_vision(vision_id: int, body: GoalVisionUpdate, request: Request):
    fields = {key: value for key, value in body.model_dump(exclude_unset=True).items()}
    if not fields:
        raise HTTPException(status_code=400, detail="No vision updates provided")
    with connect(request.app.state.db_path) as conn:
        _require_goal_vision(conn, vision_id)
        assignments = ", ".join(f"{key} = ?" for key in fields) + ", updated_at = CURRENT_TIMESTAMP"
        conn.execute(f"UPDATE goal_visions SET {assignments} WHERE id = ?", (*fields.values(), vision_id))
        return row_to_dict(conn.execute("SELECT * FROM goal_visions WHERE id = ?", (vision_id,)).fetchone())

@router.get("/api/daily-plan/{date}")
def get_daily_plan(date: str, request: Request):
    date = _validate_iso_date(date)
    with connect(request.app.state.db_path) as conn:
        plan = _get_or_create_daily_plan(conn, date)
        return _daily_plan_payload(conn, plan)

@router.put("/api/daily-plan/{date}")
def upsert_daily_plan(date: str, body: DailyPlanUpdate, request: Request):
    date = _validate_iso_date(date)
    with connect(request.app.state.db_path) as conn:
        plan = _get_or_create_daily_plan(conn, date)
        conn.execute(
            "UPDATE daily_plans SET focus = ?, notes = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (body.focus, body.notes, plan["id"]),
        )
        return row_to_dict(conn.execute("SELECT * FROM daily_plans WHERE id = ?", (plan["id"],)).fetchone())

@router.post("/api/daily-plan/{date}/items", status_code=201)
def create_daily_plan_item(date: str, body: DailyPlanItemCreate, request: Request):
    date = _validate_iso_date(date)
    with connect(request.app.state.db_path) as conn:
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

@router.patch("/api/daily-plan/items/{item_id}")
def update_daily_plan_item(item_id: int, body: DailyPlanItemUpdate, request: Request):
    fields = {key: value for key, value in body.model_dump(exclude_unset=True).items()}
    _reject_null_fields(fields, {"title", "status", "sort_order"})
    if not fields:
        raise HTTPException(status_code=400, detail="No daily plan item updates provided")
    with connect(request.app.state.db_path) as conn:
        existing = conn.execute("SELECT id FROM daily_plan_items WHERE id = ?", (item_id,)).fetchone()
        if existing is None:
            raise HTTPException(status_code=404, detail="Daily plan item not found")
        _validate_daily_plan_links(conn, fields.get("goal_id"), fields.get("everyday_item_id"))
        assignments = ", ".join(f"{key} = ?" for key in fields) + ", updated_at = CURRENT_TIMESTAMP"
        conn.execute(f"UPDATE daily_plan_items SET {assignments} WHERE id = ?", (*fields.values(), item_id))
        return _daily_plan_item_to_dict(conn.execute(_DAILY_PLAN_ITEM_SELECT + " WHERE daily_plan_items.id = ?", (item_id,)).fetchone())
