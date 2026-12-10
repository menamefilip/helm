"""Context packet construction extracted mechanically from app/main.py.

No behaviour change: main.py re-exports these names."""
from __future__ import annotations

import os
from datetime import date as dt_date
from pathlib import Path

from .db import get_run_summary, row_to_dict
from .payloads import (
    _EVERYDAY_SELECT,
    _GOAL_SELECT,
    _DAILY_PLAN_ITEM_SELECT,
    _everyday_item_to_dict,
    _memory_item_to_dict,
    _project_context_path,
    _project_file_to_dict,
    _read_project_context,
    _settings_payload,
    _team_workflow_to_dict,
)

def _context_meter_payload(conn, chat_id: int, project: dict) -> dict:
    context = _read_project_context(project)
    messages = conn.execute("SELECT role, content FROM messages WHERE chat_id = ? ORDER BY id", (chat_id,)).fetchall()
    message_chars = sum(len(row["role"] or "") + len(row["content"] or "") for row in messages)
    used_chars = len(context) + message_chars
    limit_chars = int(os.getenv("HELM_CONTEXT_LIMIT_CHARS", "60000"))
    percent = 0 if used_chars == 0 else max(1, min(100, round((used_chars / limit_chars) * 100)))
    return {
        "used_chars": used_chars,
        "limit_chars": limit_chars,
        "percent": percent,
        "message_count": len(messages),
        "project_context_chars": len(context),
    }

def _context_packet_payload(
    conn,
    chat: dict,
    project: dict,
    *,
    packet_date: str,
    max_chars: int,
    include_recent_messages: bool,
    include_runs: bool,
) -> dict:
    max_chars = max(200, min(int(max_chars or 12000), 20000))
    sections = [
        _section("identity", "Identity", _identity_context(chat, project)),
        _section("project", "Project", _project_context(project)),
        _section("memory", "Persistent memory", _memory_context(conn, project["id"], chat["id"])),
        _section("team", "TEAM workflow", _team_context(conn, project["id"], chat["id"])),
        _section("goals", "Active goals", _goals_context(conn, project["id"])),
        _section("daily", "Today", _daily_context(conn, project["id"], packet_date)),
        _section(
            "recent_messages",
            "Recent messages",
            _recent_messages_context(conn, chat["id"]) if include_recent_messages else "Skipped by request.",
        ),
        _section("runs", "Recent runs", _recent_runs_context(conn, chat["id"]) if include_runs else "Skipped by request."),
        _section("safety", "Safety", _safety_context(conn, chat["id"])),
        _section("files", "Pinned files", _pinned_files_context(conn, project["id"])),
    ]
    sections = _cap_context_sections(sections, max_chars)
    markdown = _render_context_packet(sections)
    if len(markdown) > max_chars:
        marker = "\n\n[truncated to max_chars]"
        markdown = markdown[: max_chars - len(marker)].rstrip() + marker
    return {
        "chat_id": chat["id"],
        "project_id": project["id"],
        "generated_at": dt_date.today().isoformat(),
        "char_count": len(markdown),
        "max_chars": max_chars,
        "sections": sections,
        "packet_markdown": markdown,
    }

def _section(key: str, title: str, content: str) -> dict:
    return {"key": key, "title": title, "content": content.strip() or "None."}

def _short(value: str | None, limit: int = 500) -> str:
    text = (value or "").strip()
    if len(text) <= limit:
        return text
    return text[: max(0, limit - 15)].rstrip() + " …[truncated]"

def _identity_context(chat: dict, project: dict) -> str:
    return "\n".join(
        [
            f"Chat: {chat['title']} (id={chat['id']}, mode={chat['mode']})",
            f"Project: {project['name']} (id={project['id']}, mode={project['mode_default']})",
        ]
    )

def _project_context(project: dict) -> str:
    context = _short(_read_project_context(project), 1200)
    lines = [
        f"Name: {project['name']}",
        f"Slug: {project['slug']}",
        f"Root: {project['root_path']}",
    ]
    if project.get("description"):
        lines.append(f"Description: {_short(project['description'], 240)}")
    lines.append("CONTEXT.md excerpt: " + (context or "empty"))
    return "\n".join(lines)

def _memory_context(conn, project_id: int, chat_id: int) -> str:
    rows = [
        _memory_item_to_dict(row)
        for row in conn.execute(
            """
            SELECT * FROM memory_items
            WHERE status = 'active'
            AND (
                project_id = ? OR chat_id = ? OR scope IN ('global','user')
            )
            ORDER BY confidence DESC, id DESC
            LIMIT 10
            """,
            (project_id, chat_id),
        )
    ]
    if not rows:
        return "No active memory."
    lines = []
    for item in rows:
        target = item.get("scope") or "global"
        lines.append(f"- [{item['kind']}/{target}/c{item['confidence']}] {_short(item['content'], 260)}")
    return "\n".join(lines)

def _team_context(conn, project_id: int, chat_id: int) -> str:
    workflows = [
        _team_workflow_to_dict(conn, row)
        for row in conn.execute(
            """
            SELECT * FROM team_workflows
            WHERE status = 'active' AND project_id = ? AND (chat_id = ? OR chat_id IS NULL)
            ORDER BY id DESC
            LIMIT 5
            """,
            (project_id, chat_id),
        )
    ]
    if not workflows:
        return "No active TEAM workflow."
    lines = []
    for workflow in workflows:
        lines.append(f"- Workflow #{workflow['id']}: {workflow['title']} ({workflow['current_role']})")
        for step in workflow.get("steps", [])[:8]:
            lines.append(f"  - [{step['status']}] {step['role']}: {_short(step['title'], 180)}")
    return "\n".join(lines)

def _goals_context(conn, project_id: int) -> str:
    rows = [
        row_to_dict(row)
        for row in conn.execute(
            _GOAL_SELECT + " WHERE project_goals.project_id = ? AND project_goals.status = 'active' ORDER BY project_goals.id LIMIT 12",
            (project_id,),
        )
    ]
    if not rows:
        return "No active goals."
    lines: list[str] = []
    seen_visions: set[str] = set()
    for goal in rows:
        if goal.get("vision_title") and goal["vision_title"] not in seen_visions:
            seen_visions.add(goal["vision_title"])
            lines.append(f"Vision: {goal['vision_title']}")
        suffixes = []
        if goal.get("parent_goal_title"):
            suffixes.append(f"parent: {goal['parent_goal_title']}")
        if goal.get("target_date"):
            suffixes.append(f"target: {goal['target_date']}")
        line = f"- [{goal['horizon']}] {goal['title']}"
        if suffixes:
            line += " (" + "; ".join(suffixes) + ")"
        if goal.get("description"):
            line += f" — {_short(goal['description'], 180)}"
        lines.append(line)
    return "\n".join(lines)

def _daily_context(conn, project_id: int, packet_date: str) -> str:
    plan = conn.execute("SELECT * FROM daily_plans WHERE date = ?", (packet_date,)).fetchone()
    lines = [f"Date: {packet_date}"]
    if plan is None:
        lines.append("Focus: none")
    else:
        plan_dict = row_to_dict(plan)
        lines.append("Focus: " + (plan_dict.get("focus") or "none"))
        if plan_dict.get("notes"):
            lines.append("Notes: " + _short(plan_dict["notes"], 240))
        items = [
            row_to_dict(row)
            for row in conn.execute(
                _DAILY_PLAN_ITEM_SELECT
                + " WHERE daily_plan_items.daily_plan_id = ? AND daily_plan_items.status = 'open' ORDER BY daily_plan_items.sort_order, daily_plan_items.id LIMIT 8",
                (plan_dict["id"],),
            )
        ]
        for item in items:
            details = []
            if item.get("goal_title"):
                details.append(f"goal: {item['goal_title']}")
            if item.get("everyday_title"):
                details.append(f"everyday: {item['everyday_title']}")
            lines.append("- " + item["title"] + (" (" + "; ".join(details) + ")" if details else ""))
    today_items = [
        _everyday_item_to_dict(row)
        for row in conn.execute(
            _EVERYDAY_SELECT
            + " WHERE everyday_items.status = 'open' AND everyday_items.bucket = 'today' AND (everyday_items.project_id = ? OR everyday_items.project_id IS NULL) ORDER BY everyday_items.priority, everyday_items.id LIMIT 8",
            (project_id,),
        )
    ]
    if today_items:
        lines.append("Today bucket:")
        for item in today_items:
            goal = f" (goal: {item['goal_title']})" if item.get("goal_title") else ""
            lines.append(f"- {item['title']}{goal}")
    return "\n".join(lines)

def _recent_messages_context(conn, chat_id: int, limit: int = 8) -> str:
    rows = list(
        conn.execute(
            "SELECT role, content, created_at FROM messages WHERE chat_id = ? AND role IN ('user','assistant') ORDER BY id DESC LIMIT ?",
            (chat_id, limit),
        )
    )
    rows.reverse()
    if not rows:
        return "No recent user/assistant messages."
    return "\n".join(f"- {row['role']}: {_short(row['content'], 500)}" for row in rows)

def _recent_runs_context(conn, chat_id: int, limit: int = 5) -> str:
    runs = [row_to_dict(row) for row in conn.execute("SELECT * FROM runs WHERE chat_id = ? ORDER BY id DESC LIMIT ?", (chat_id, limit))]
    if not runs:
        return "No recent runs."
    lines = []
    for run in runs:
        event_rows = [
            row["type"]
            for row in conn.execute("SELECT type FROM run_events WHERE run_id = ? ORDER BY id DESC LIMIT 4", (run["id"],))
        ]
        line = f"- Run #{run['id']}: status={run['status']}, stage={run['current_stage']}/{run['stage_status']}"
        if run.get("error"):
            line += f", error={_short(run['error'], 160)}"
        if run.get("artifact_path"):
            line += f", artifact_path={run['artifact_path']}"
        summary = get_run_summary(conn, run["id"])
        if summary:
            line += f", summary={_short(summary['summary'], 200)}"
            if summary.get("next_actions"):
                line += f", next={_short(summary['next_actions'], 100)}"
        if event_rows:
            line += ", latest_events=" + ",".join(event_rows)
        lines.append(line)
    return "\n".join(lines)

def _safety_context(conn, chat_id: int) -> str:
    safety = _settings_payload(conn)["safety_policy_enabled"]
    return "\n".join([f"Safety policy: {'ON' if safety else 'OFF'}", "Policy note: Ask before external action."])

def _pinned_files_context(conn, project_id: int) -> str:
    rows = [_project_file_to_dict(row) for row in conn.execute("SELECT * FROM project_files WHERE project_id = ? AND pinned = 1 ORDER BY id LIMIT 12", (project_id,))]
    if not rows:
        return "No pinned files."
    return "\n".join(f"- {row['path']} ({row['kind']}; label={row['label'] or 'none'})" for row in rows)

def _render_context_packet(sections: list[dict]) -> str:
    parts = ["# Helm Context Packet"]
    for section in sections:
        parts.append(f"\n## {section['title']}\n{section['content']}")
    return "\n".join(parts).strip()

def _cap_context_sections(sections: list[dict], max_chars: int) -> list[dict]:
    capped = [dict(section) for section in sections]
    marker = " …[truncated]"
    for _ in range(40):
        markdown = _render_context_packet(capped)
        if len(markdown) <= max_chars:
            return capped
        longest = max(capped, key=lambda section: len(section["content"]))
        if len(longest["content"]) <= len(marker) + 8:
            break
        overflow = len(markdown) - max_chars
        next_limit = max(len(marker) + 8, len(longest["content"]) - overflow - 20)
        longest["content"] = _short(longest["content"], next_limit)
    return capped
