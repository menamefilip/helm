"""Team workflow step routes. Extracted mechanically from app.main create_app.

No behaviour change: routes, payloads and error details are identical.
Connection access goes through app.state.db_path (set by create_app)."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request

from ..db import connect, row_to_dict
from ..payloads import (
    _reject_null_fields,
    _team_workflow_step_to_dict,
)
from ..runtime_bridge import STAGE_LABELS, _record_run_event
from ..schemas import (
    TeamWorkflowStepCreate,
    TeamWorkflowStepSpawn,
    TeamWorkflowStepUpdate,
)
from .projects import _require_chat, _require_project, _require_run_with_artifacts


router = APIRouter()


@router.post("/api/team-workflows/{workflow_id}/steps", status_code=201)
def create_team_workflow_step(workflow_id: int, body: TeamWorkflowStepCreate, request: Request):
    with connect(request.app.state.db_path) as conn:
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

@router.patch("/api/team-workflows/{workflow_id}/steps/{step_id}")
def update_team_workflow_step(workflow_id: int, step_id: int, body: TeamWorkflowStepUpdate, request: Request):
    fields = {key: value for key, value in body.model_dump(exclude_unset=True).items()}
    _reject_null_fields(fields, {"role", "title", "status", "notes", "sort_order", "agent_goal", "agent_status", "self_report", "verified_evidence"})
    if not fields:
        raise HTTPException(status_code=400, detail="No team workflow step updates provided")
    with connect(request.app.state.db_path) as conn:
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

@router.post("/api/team-workflows/{workflow_id}/steps/{step_id}/spawn", status_code=202)
def spawn_team_workflow_step(request: Request, workflow_id: int, step_id: int, body: TeamWorkflowStepSpawn = TeamWorkflowStepSpawn()):
    with connect(request.app.state.db_path) as conn:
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
        with connect(request.app.state.db_path) as conn:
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
        with connect(request.app.state.db_path) as conn:
            conn.execute(
                "UPDATE team_workflow_steps SET spawn_status = 'failed', agent_status = 'failed', updated_at = CURRENT_TIMESTAMP WHERE id = ? AND workflow_id = ?",
                (step_id, workflow_id),
            )
        raise HTTPException(status_code=500, detail=f"Failed to spawn executor: {exc}")

@router.get("/api/team-workflows/{workflow_id}/steps/{step_id}/spawn")
def get_team_workflow_spawn_status(workflow_id: int, step_id: int, request: Request):
    with connect(request.app.state.db_path) as conn:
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


