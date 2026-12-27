"""Payload/serializer helpers extracted mechanically from app/main.py.

No behaviour change: main.py re-exports these names."""
from __future__ import annotations

import json
import os
from pathlib import Path

from fastapi import HTTPException

from .db import list_run_summaries_by_project, row_to_dict

STAGE_SEQUENCE = ["input", "plan", "execute", "review", "final_output"]

_EVERYDAY_SELECT = """
SELECT everyday_items.*, projects.name AS project_name, projects.slug AS project_slug,
       project_goals.title AS goal_title, project_goals.horizon AS goal_horizon
FROM everyday_items
LEFT JOIN projects ON projects.id = everyday_items.project_id
LEFT JOIN project_goals ON project_goals.id = everyday_items.goal_id
"""

_GOAL_SELECT = """
SELECT project_goals.*, goal_visions.title AS vision_title, parent.title AS parent_goal_title
FROM project_goals
LEFT JOIN goal_visions ON goal_visions.id = project_goals.vision_id
LEFT JOIN project_goals AS parent ON parent.id = project_goals.parent_goal_id
"""

_DAILY_PLAN_ITEM_SELECT = """
SELECT daily_plan_items.*, project_goals.title AS goal_title, everyday_items.title AS everyday_title
FROM daily_plan_items
LEFT JOIN project_goals ON project_goals.id = daily_plan_items.goal_id
LEFT JOIN everyday_items ON everyday_items.id = daily_plan_items.everyday_item_id
"""

def _metadata_dict(value: str | None) -> dict:
    try:
        parsed = json.loads(value or "{}")
    except json.JSONDecodeError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _everyday_item_to_dict(row) -> dict:
    return row_to_dict(row)

def _project_goal_to_dict(conn, goal_id: int) -> dict:
    row = conn.execute(_GOAL_SELECT + " WHERE project_goals.id = ?", (goal_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Project goal not found")
    return row_to_dict(row)

def _daily_plan_item_to_dict(row) -> dict:
    return row_to_dict(row)

def _daily_plan_payload(conn, plan: dict) -> dict:
    items = [
        _daily_plan_item_to_dict(row)
        for row in conn.execute(
            _DAILY_PLAN_ITEM_SELECT + " WHERE daily_plan_items.daily_plan_id = ? ORDER BY daily_plan_items.sort_order, daily_plan_items.id",
            (plan["id"],),
        )
    ]
    return {"plan": plan, "items": items}

def _everyday_payload(conn) -> dict:
    rows = [
        _everyday_item_to_dict(row)
        for row in conn.execute(
            _EVERYDAY_SELECT + " WHERE everyday_items.status = 'open' ORDER BY everyday_items.priority, everyday_items.id"
        )
    ]
    buckets = {bucket: [] for bucket in ["today", "inbox", "waiting", "later"]}
    for row in rows:
        buckets.setdefault(row["bucket"], []).append(row)
    open_loops = [row for row in rows if row["bucket"] in {"today", "waiting"}]
    next_item = None
    for bucket in ["today", "inbox", "waiting", "later"]:
        if buckets.get(bucket):
            next_item = buckets[bucket][0]
            break
    next_action = (
        {"title": next_item["title"], "source": next_item["bucket"], "item_id": next_item["id"]}
        if next_item
        else {"title": "Zachyť prvú vec do Inboxu", "source": "empty"}
    )
    return {
        "today": buckets["today"],
        "inbox": buckets["inbox"],
        "waiting": buckets["waiting"],
        "later": buckets["later"],
        "open_loops": open_loops,
        "next_action": next_action,
    }

def _telegram_inbox_to_dict(row) -> dict:
    item = row_to_dict(row)
    item["metadata"] = _metadata_dict(item.pop("metadata_json", "{}"))
    return item

def _telegram_outbox_to_dict(row) -> dict:
    item = row_to_dict(row)
    item["metadata"] = _metadata_dict(item.pop("metadata_json", "{}"))
    item["external_send"] = "blocked_until_explicit_approval"
    return item

def _telegram_sync_payload(conn) -> dict:
    inbox = [
        _telegram_inbox_to_dict(row)
        for row in conn.execute("SELECT * FROM telegram_inbox WHERE status != 'archived' ORDER BY id DESC LIMIT 8")
    ]
    outbox = [
        _telegram_outbox_to_dict(row)
        for row in conn.execute("SELECT * FROM telegram_outbox WHERE status != 'archived' ORDER BY id DESC LIMIT 8")
    ]
    interval_raw = _app_setting(conn, "telegram_sync_interval_seconds", "300")
    try:
        interval_seconds = int(interval_raw)
    except ValueError:
        interval_seconds = 300
    auto_sync = {
        "enabled": _bool_setting(conn, "telegram_auto_sync_enabled", True),
        "read_allowed": _bool_setting(conn, "telegram_read_allowed", True),
        "auto_send_allowed": False,
        "interval_seconds": interval_seconds,
        "last_sync_at": _app_setting(conn, "telegram_last_sync_at", ""),
        "last_sync_status": _app_setting(conn, "telegram_last_sync_status", "idle"),
        "last_sync_error": _app_setting(conn, "telegram_last_sync_error", ""),
        "source": _app_setting(conn, "telegram_last_source", "hermes_state_db"),
    }
    return {
        "mode": "practical_autonomy_read_only",
        "external_send": "blocked_until_explicit_approval",
        "auto_sync": auto_sync,
        "inbox": inbox,
        "outbox": outbox,
        "counts": {
            "inbox_new": conn.execute("SELECT COUNT(*) AS c FROM telegram_inbox WHERE status = 'new'").fetchone()["c"],
            "outbox_draft": conn.execute("SELECT COUNT(*) AS c FROM telegram_outbox WHERE status = 'draft'").fetchone()["c"],
        },
    }

def _memory_item_to_dict(row) -> dict:
    item = row_to_dict(row)
    item["metadata"] = _metadata_dict(item.pop("metadata_json", "{}"))
    return item

def _team_workflow_step_to_dict(row) -> dict:
    return row_to_dict(row)

def _team_workflow_to_dict(conn, row) -> dict:
    item = row_to_dict(row)
    item["steps"] = [
        _team_workflow_step_to_dict(step)
        for step in conn.execute("SELECT * FROM team_workflow_steps WHERE workflow_id = ? ORDER BY sort_order, id", (item["id"],))
    ]
    return item

def _project_file_to_dict(row) -> dict:
    data = row_to_dict(row)
    data["pinned"] = bool(data.get("pinned"))
    return data

def _stage_defaults(conn, project_id: int) -> list[dict]:
    rows = {row["stage"]: row_to_dict(row) for row in conn.execute("SELECT * FROM project_stage_defaults WHERE project_id = ?", (project_id,))}
    return [
        rows.get(stage, {"project_id": project_id, "stage": stage, "instructions": "", "artifact_template": ""})
        for stage in STAGE_SEQUENCE
    ]

def _project_workspace_payload(conn, project: dict) -> dict:
    project_id = project["id"]
    context_path = _project_context_path(project)
    context = context_path.read_text(encoding="utf-8") if context_path.exists() else ""
    run_history = [
        row_to_dict(row)
        for row in conn.execute(
            """
            SELECT runs.*, chats.title AS chat_title
            FROM runs
            JOIN chats ON chats.id = runs.chat_id
            WHERE chats.project_id = ?
            ORDER BY runs.id DESC
            LIMIT 20
            """,
            (project_id,),
        )
    ]
    return {
        "project": project,
        "context": {"path": str(context_path), "content": context},
        "goals": [row_to_dict(row) for row in conn.execute(_GOAL_SELECT + " WHERE project_goals.project_id = ? ORDER BY project_goals.id", (project_id,))],
        "tasks": [row_to_dict(row) for row in conn.execute("SELECT * FROM project_tasks WHERE project_id = ? ORDER BY id", (project_id,))],
        "files": [_project_file_to_dict(row) for row in conn.execute("SELECT * FROM project_files WHERE project_id = ? ORDER BY id", (project_id,))],
        "notes": [row_to_dict(row) for row in conn.execute("SELECT * FROM project_notes WHERE project_id = ? ORDER BY id", (project_id,))],
        "stage_defaults": _stage_defaults(conn, project_id),
        "run_summaries": list_run_summaries_by_project(conn, project_id, limit=10),
        "run_history": run_history,
    }

def _app_setting(conn, key: str, default: str = "") -> str:
    row = conn.execute("SELECT value FROM app_settings WHERE key = ?", (key,)).fetchone()
    return default if row is None else row["value"]

def _set_app_setting(conn, key: str, value: str) -> None:
    conn.execute(
        "INSERT INTO app_settings(key, value, updated_at) VALUES (?, ?, CURRENT_TIMESTAMP) ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = CURRENT_TIMESTAMP",
        (key, value),
    )

def _bool_setting(conn, key: str, default: bool = False) -> bool:
    value = _app_setting(conn, key, "1" if default else "0")
    return value not in {"0", "false", "False", "off", ""}

def _settings_payload(conn) -> dict:
    theme_id = _app_setting(conn, "theme_id", "helm-default")
    if theme_id not in {"helm-default", "helm-rpg"}:
        theme_id = "helm-default"
    return {
        "safety_policy_enabled": _bool_setting(conn, "safety_policy_enabled", True),
        "theme_id": theme_id,
        "themes": [
            {"id": "helm-default", "name": "Helm Default"},
            {"id": "helm-rpg", "name": "Helm RPG"},
        ],
    }

def _project_context_path(project: dict) -> Path:
    root = Path(project["root_path"]).expanduser().resolve()
    path = (root / "CONTEXT.md").resolve()
    if path != root and root not in path.parents:
        raise HTTPException(status_code=400, detail="Invalid project context path")
    return path

def _read_project_context(project: dict) -> str:
    path = _project_context_path(project)
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8")


def _reject_null_fields(fields: dict, names: set[str]) -> None:
    null_fields = sorted(name for name in names if name in fields and fields[name] is None)
    if null_fields:
        raise HTTPException(status_code=400, detail=f"Fields cannot be null: {', '.join(null_fields)}")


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


def _require_project_goal(conn, goal_id: int) -> dict:
    row = conn.execute("SELECT * FROM project_goals WHERE id = ?", (goal_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Project goal not found")
    return row_to_dict(row)


def _require_goal_vision(conn, vision_id: int) -> dict:
    row = conn.execute("SELECT * FROM goal_visions WHERE id = ?", (vision_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Goal vision not found")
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


def _validate_iso_date(value: str) -> str:
    from datetime import date

    try:
        date.fromisoformat(value or "")
    except ValueError:
        raise HTTPException(status_code=400, detail="Date must use YYYY-MM-DD")
    return value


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
