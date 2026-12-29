"""Run routes. Extracted mechanically from app.main create_app.

No behaviour change. Domain helpers used only here live in this module;
main.py re-exports them for compatibility."""
from __future__ import annotations

import json
import os
import re
import sqlite3
import subprocess
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse

from ..db import connect, create_or_update_run_summary, get_run_summary, row_to_dict
from ..git_tools import _repo_diff_payload, _undo_run_patch
from ..payloads import _team_workflow_to_dict, _telegram_outbox_to_dict
from ..routes.projects import (
    _conn,
    _require_chat,
    _require_project,
    _require_run_with_artifacts,
    _validated_stage,
)
from ..runtime_bridge import (
    _get_token_refresh_seconds,
    _harvest_runtime_tool_events,
    _ingest_runtime_events,
    _is_token_exhaustion_error,
    _matched_token_pattern,
    _record_run_event,
    _runtime_state_db_path,
    _scrub_secrets,
    _seconds_from_now_iso,
    _start_runtime_bridge_background,
    stop_run_process,
)
from ..source_sandbox import _validate_source_root
from ..schemas import (
    ArtifactUpdate,
    RerunStageRequest,
    RunSummaryCreate,
    RunSummaryResponse,
    RunTokenRefreshResponse,
    RuntimeStartRequest,
    StageAdvanceRequest,
    TeamWorkflowTemplateCreate,
    TelegramRunReportCreate,
)
from ..sse import sse_broadcaster
from ..workspace import (
    WRITABLE_ARTIFACTS,
    resolve_artifact,
    resolve_artifact_version,
    list_artifact_versions,
    list_artifacts,
    save_artifact_version,
)

router = APIRouter()

STAGE_SEQUENCE = ["input", "plan", "execute", "review", "final_output"]
STAGE_LABELS = {
    "input": "Input",
    "plan": "Plan",
    "execute": "Execute",
    "review": "Review",
    "final_output": "Final output",
}
LIVE_TOOLS_RECENT = 12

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

LIVE_STDOUT_TAIL_BYTES = 8000

@router.post("/api/runs/{run_id}/team-workflow-template", status_code=201)
def create_run_team_workflow_template(run_id: int, body: TeamWorkflowTemplateCreate, request: Request = None):
    template_steps = [
        ("planner", "Plan scope and split work", "active", "Plan the TEAM run scope and define handoff-ready subtasks. Distinguish assumptions from verified context.", "Plan scope and split work", "running", 10),
        ("executor", "Implement or execute assigned work", "pending", "Executor/implementer self-report belongs here; it is not verified evidence until reviewer/verifier checks it.", "Implement or execute assigned work", "queued", 20),
        ("reviewer", "Review self-report and risks", "pending", "Self-report review: identify gaps, unsafe assumptions, and missing tests before verifier signs off.", "Review executor self-report and risks", "queued", 30),
        ("verifier", "Verify evidence before completion", "pending", "Parent verification requires verified evidence: tests, file reads, browser/API smoke, or concrete artifact handles.", "Verify evidence before completion", "queued", 40),
    ]
    with _conn(request) as conn:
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

@router.get("/api/runs/{run_id}/live")
def get_run_live_progress(run_id: int, request: Request = None):
    with _conn(request) as conn:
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

@router.get("/api/runs/{run_id}/diff")
def get_run_diff(run_id: int, request: Request = None):
    with _conn(request) as conn:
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
        source_root = _validate_source_root(source_root_raw, request.app.state.allowed_source_roots)
        return _repo_diff_payload(run_id, repo=source_root, scope="project_source_root")
    return _repo_diff_payload(run_id)

@router.post("/api/runs/{run_id}/undo")
def undo_run_changes(run_id: int, request: Request = None):
    """S4: reverse-apply the run's changes in its project's source root.

    Fail-closed: requires a configured source_root, a recorded base
    commit, and a git repo at that root. Uses `git apply -R` on the diff
    base_commit..HEAD+working-tree, so only the run's own hunks revert.
    """
    with _conn(request) as conn:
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
    source_root = _validate_source_root(source_root_raw, request.app.state.allowed_source_roots)
    base_commit = str(run.get("base_commit") or "").strip()
    if not base_commit or not re.fullmatch(r"[0-9a-fA-F]{7,64}", base_commit):
        raise HTTPException(status_code=409, detail="Run has no recorded base_commit; undo is unavailable")
    # Safety: reversing `git diff base..worktree` would also revert every
    # COMMIT made after the run (field bug 2026-12-28: ten commits were
    # wiped from the working tree). Undo is only sound while HEAD is still
    # the run's base — otherwise the caller should use Push/Revert instead.
    head_check = subprocess.run(
        ["git", "-C", str(source_root), "rev-list", "--count", f"{base_commit}..HEAD"],
        capture_output=True, text=True, timeout=15, check=False,
    )
    if head_check.returncode == 0:
        try:
            commits_since = int((head_check.stdout or "0").strip())
        except ValueError:
            commits_since = 0
        if commits_since > 0:
            raise HTTPException(
                status_code=409,
                detail=f"Undo refused: {commits_since} commit(s) were made after this run — "
                       "reverse-apply would revert them too. Use Revert/Push instead.",
            )
    result = _undo_run_patch(source_root, base_commit)
    if result["exit_code"] != 0:
        raise HTTPException(status_code=409, detail=f"Undo failed: {result['stderr'][:300]}")
    return {"run_id": run_id, "undone": True, "source_root": str(source_root), "base_commit": base_commit}

@router.post("/api/runs/{run_id}/revert-file")
def revert_run_file(run_id: int, body: dict, request: Request = None):
    """Revert ONE file: git checkout HEAD -- <path>.

    Unlike undo_run_changes (whole base..worktree reverse-apply, refused
    when commits landed later), this touches exactly the named file —
    other files and commits are never affected.
    """
    path = str(body.get("path") or "").strip()
    if not path:
        raise HTTPException(status_code=400, detail="Missing path")
    if Path(path).is_absolute() or ".." in Path(path).parts:
        raise HTTPException(status_code=400, detail="Path escapes repository")
    with _conn(request) as conn:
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
        raise HTTPException(status_code=409, detail="Revert requires a configured project source_root")
    source_root = _validate_source_root(source_root_raw, request.app.state.allowed_source_roots)

    # The file must exist in HEAD — reverting an untracked file 409s from
    # git anyway, but fail early with a clear message.
    probe = subprocess.run(
        ["git", "-C", str(source_root), "cat-file", "-e", f"HEAD:{path}"],
        capture_output=True, text=True, timeout=15, check=False,
    )
    if probe.returncode != 0:
        raise HTTPException(status_code=409, detail=f"'{path}' is not tracked in HEAD — nothing to revert")

    result = subprocess.run(
        ["git", "-C", str(source_root), "checkout", "HEAD", "--", path],
        capture_output=True, text=True, timeout=20, check=False,
    )
    if result.returncode != 0:
        raise HTTPException(status_code=500, detail=f"revert failed: {(result.stderr or '')[:300]}")
    return {"run_id": run_id, "reverted": True, "path": path}


@router.get("/api/runs/{run_id}/events")
def list_run_events(run_id: int, request: Request = None):
    with _conn(request) as conn:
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

@router.post("/api/runs/{run_id}/telegram-report", status_code=201)
def create_run_telegram_report(run_id: int, body: TelegramRunReportCreate, request: Request = None):
    with _conn(request) as conn:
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

@router.get("/api/runs/{run_id}/stages")
def get_run_stages(run_id: int, request: Request = None):
    with _conn(request) as conn:
        run = _require_run_with_artifacts(conn, run_id)
    return {
        "run": run,
        "stages": _stage_progress(run),
        "needs_attention": bool(run.get("needs_attention")),
        "attention_reason": str(run.get("attention_reason") or ""),
        "attention_details": _parse_attention_details(run),
        # C6: per-run token usage (fail-soft -> null when unknown)
        "usage": _run_usage(str(run.get("artifact_path") or "")),
    }

def _parse_attention_details(run: dict) -> dict:
    """Gate evidence (failing test names, changed files, pre-existing verdict).

    Stored as JSON text; malformed/absent data degrades to {} — the UI shows
    the plain reason either way.
    """
    raw = str(run.get("attention_details") or "").strip()
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
    except (TypeError, ValueError):
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _run_usage(artifact_path: str) -> dict | None:
    """C6: token usage for THIS run, read from the runtime's Hermes state.db.

    Matches the sessions row whose `cwd` is exactly the run's artifact dir —
    the same rule `_harvest_runtime_tool_events` uses. Fail-soft by design:
    a missing db, a foreign schema or no matching session all return None so
    the console never shows another run's tokens or an invented cost.

    A dollar figure is reported ONLY when Hermes priced the session
    (`cost_status` not unknown); today every session is unpriced, so the
    payload carries `cost_known: false` and no `cost_usd`.
    """
    if not artifact_path:
        return None
    state_db = _runtime_state_db_path()
    if state_db is None:
        return None
    try:
        source = sqlite3.connect(f"file:{state_db}?mode=ro", uri=True)
        source.row_factory = sqlite3.Row
    except sqlite3.Error:
        return None
    try:
        row = source.execute(
            "SELECT model, input_tokens, output_tokens, cache_read_tokens, "
            "estimated_cost_usd, actual_cost_usd, cost_status "
            "FROM sessions WHERE cwd = ? ORDER BY started_at DESC LIMIT 1",
            (artifact_path,),
        ).fetchone()
    except sqlite3.Error:
        return None
    finally:
        source.close()
    if row is None:
        return None
    status = str(row["cost_status"] or "unknown")
    priced = status not in ("unknown", "")
    cost = row["actual_cost_usd"] if row["actual_cost_usd"] is not None else row["estimated_cost_usd"]
    usage = {
        "model": row["model"],
        "input_tokens": int(row["input_tokens"] or 0),
        "output_tokens": int(row["output_tokens"] or 0),
        "cache_read_tokens": int(row["cache_read_tokens"] or 0),
        "cost_known": bool(priced),
    }
    if priced and cost is not None:
        usage["cost_usd"] = float(cost)
    return usage


@router.get("/api/runs/needs-attention")
def runs_needing_attention(limit: int = 20, request: Request = None):
    """Runs that finished but genuinely need Filip: failing tests, errors,
    or external actions. Distinguishes 'waiting for you' from 'done'."""
    with _conn(request) as conn:
        rows = conn.execute(
            """SELECT id, chat_id, status, current_stage, prompt, attention_reason,
                      attention_details, started_at
               FROM runs
               WHERE needs_attention = 1 AND status NOT IN ('approved', 'completed')
               ORDER BY id DESC LIMIT ?""",
            (max(1, min(limit, 100)),),
        ).fetchall()
    runs = [row_to_dict(row) for row in rows]
    for run in runs:
        run["attention_details"] = _parse_attention_details(run)
    return {"count": len(runs), "runs": runs}

@router.get("/api/runs/{run_id}/terminal")
def get_run_terminal(run_id: int, lines: int = 200, request: Request = None):
    """Tail the runtime stdout + stderr logs.

    Deliberately bounded: the panel shows the newest N lines only, because
    dumping a full log is what makes a console unusable. Secrets are scrubbed
    since this is rendered straight into the UI.
    """
    with _conn(request) as conn:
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

@router.post("/api/runs/{run_id}/advance-stage")
def advance_stage(run_id: int, body: StageAdvanceRequest, request: Request = None):
    with _conn(request) as conn:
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

@router.post("/api/runs/{run_id}/summary", status_code=201)
def create_run_summary(run_id: int, body: RunSummaryCreate, request: Request = None):
    with _conn(request) as conn:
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

@router.get("/api/runs/{run_id}/summary")
def read_run_summary(run_id: int, request: Request = None):
    with _conn(request) as conn:
        _require_run_with_artifacts(conn, run_id)
        summary = get_run_summary(conn, run_id)
        if summary is None:
            raise HTTPException(status_code=404, detail="No summary for this run")
        return RunSummaryResponse(**summary)

@router.get("/api/runs/{run_id}/artifacts")
def get_run_artifacts(run_id: int, request: Request = None):
    with _conn(request) as conn:
        run = _require_run_with_artifacts(conn, run_id)
    return {"artifacts": list_artifacts(run["artifact_path"])}

@router.get("/api/runs/{run_id}/artifact-versions/{artifact_name:path}")
def get_artifact_versions(run_id: int, artifact_name: str, version: str | None = None, request: Request = None):
    with _conn(request) as conn:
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

@router.get("/api/runs/{run_id}/artifacts/{artifact_name:path}")
def read_run_artifact(run_id: int, artifact_name: str, request: Request = None):
    with _conn(request) as conn:
        run = _require_run_with_artifacts(conn, run_id)
    path = _safe_artifact_path(run["artifact_path"], artifact_name)
    if not path.exists() or not path.is_file():
        raise HTTPException(status_code=404, detail="Artifact not found")
    return {"name": path.name, "content": path.read_text(encoding="utf-8")}

@router.put("/api/runs/{run_id}/artifacts/{artifact_name:path}")
def update_run_artifact(run_id: int, artifact_name: str, body: ArtifactUpdate, request: Request = None):
    with _conn(request) as conn:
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

@router.post("/api/runs/{run_id}/approve")
def approve_run(run_id: int, body: StageAdvanceRequest, request: Request = None):
    with _conn(request) as conn:
        run = _require_run_with_artifacts(conn, run_id)
        updates = {"status": "approved"}
        if run.get("current_stage") == "review":
            updates["current_stage"] = "final_output"
            updates["stage_status"] = "active"
            conn.execute(
                "UPDATE runs SET status = ?, current_stage = ?, stage_status = ?, needs_attention = 0, attention_reason = '', attention_details = '' WHERE id = ?",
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
            conn.execute(
                "UPDATE runs SET status = ?, needs_attention = 0, attention_reason = '', attention_details = '' WHERE id = ?",
                ("approved", run_id),
            )
        _record_run_event(conn, run_id, "approved", {"note": body.note}, run["artifact_path"])
        row = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
        return row_to_dict(row)

@router.post("/api/runs/{run_id}/rerun-stage")
def rerun_stage(run_id: int, body: RerunStageRequest, request: Request = None):
    with _conn(request) as conn:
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

@router.post("/api/runs/{run_id}/runtime/start")
def start_runtime(run_id: int, body: RuntimeStartRequest, request: Request = None):
    with _conn(request) as conn:
        run = _require_run_with_artifacts(conn, run_id)
        result = _start_runtime_bridge_background(
            conn,
            request.app.state.db_path,
            run,
            request.app.state.runtime_command,
            body.timeout_seconds,
            workspace_root=request.app.state.workspace_root,
            allowed_source_roots=request.app.state.allowed_source_roots,
            source_root_sandbox_ready=request.app.state.source_root_sandbox_ready,
            source_root_runtime_command=request.app.state.source_root_runtime_command,
            source_root_profile=request.app.state.source_root_sandbox_profile,
            source_root_image=request.app.state.source_root_sandbox_image,
        )
        row = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
        updated = row_to_dict(row)
        return JSONResponse(status_code=202, content={"run": updated, "runtime": result, "stages": _stage_progress(updated)})

@router.post("/api/runs/{run_id}/runtime/stop")
def stop_runtime(run_id: int, request: Request = None):
    """Stop a running run: kill its subprocess, mark it cancelled.

    Always finalises the row: after a uvicorn --reload the in-memory Popen
    handle and its worker thread are gone, so nothing else would ever move
    the run out of status='running'. The endpoint owns that transition.
    """
    with _conn(request) as conn:
        run = _require_run_with_artifacts(conn, run_id)
        status = str(run.get("status") or "").lower()
        if status != "running":
            return JSONResponse(
                status_code=409,
                content={"detail": f"Run is not running (status={status})", "run": run},
            )
        stopped = stop_run_process(run_id)
        _record_run_event(
            conn,
            run_id,
            "runtime_stop_requested",
            {"process_stopped": stopped},
            run["artifact_path"],
        )
        # Idempotent with the worker's own cancelled transition (same values);
        # the only way the row ever leaves 'running' when the worker died.
        conn.execute(
            "UPDATE runs SET status = ?, current_stage = ?, stage_status = ?, finished_at = COALESCE(finished_at, CURRENT_TIMESTAMP) WHERE id = ?",
            ("cancelled", "execute", "done", run_id),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
        return JSONResponse(
            status_code=202,
            content={"run": row_to_dict(row), "stopped": stopped, "stages": _stage_progress(row_to_dict(row))},
        )


@router.get("/api/runs/{run_id}/token-refresh")
def get_token_refresh_status(run_id: int, request: Request = None):
    with _conn(request) as conn:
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

@router.post("/api/runs/{run_id}/token-refresh/retry")
def retry_after_token_refresh(run_id: int, body: RuntimeStartRequest, request: Request = None):
    with _conn(request) as conn:
        run = _require_run_with_artifacts(conn, run_id)
        status = str(run.get("status") or "").lower()
        if status != "waiting_for_tokens":
            raise HTTPException(status_code=409, detail="Run is not waiting for token refresh")
        result = _start_runtime_bridge_background(
            conn,
            request.app.state.db_path,
            run,
            request.app.state.runtime_command,
            body.timeout_seconds,
            workspace_root=request.app.state.workspace_root,
            allowed_source_roots=request.app.state.allowed_source_roots,
            source_root_sandbox_ready=request.app.state.source_root_sandbox_ready,
            source_root_runtime_command=request.app.state.source_root_runtime_command,
            source_root_profile=request.app.state.source_root_sandbox_profile,
            source_root_image=request.app.state.source_root_sandbox_image,
        )
        row = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
        updated = row_to_dict(row)
        return JSONResponse(status_code=202, content={"run": updated, "runtime": result, "stages": _stage_progress(updated)})
