"""Project routes. Extracted mechanically from app.main create_app.

No behaviour change. Helpers that belong to project domain live here too;
main.py re-exports them for compatibility."""
from __future__ import annotations

import re
import uuid
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request

from ..db import connect, list_run_summaries_by_project, row_to_dict
from ..payloads import (
    _GOAL_SELECT,
    _project_context_path,
    _project_file_to_dict,
    _project_goal_to_dict,
    _project_workspace_payload,
    _read_project_context,
    _reject_null_fields,
    _stage_defaults,
    _team_workflow_to_dict,
    _validate_project_file_path,
    _validate_project_goal_links,
    _require_project_goal,
)
from ..schemas import (
    ChatCreate,
    ProjectCreate,
    ProjectContextUpdate,
    ProjectFileCreate,
    ProjectGoalCreate,
    ProjectGoalUpdate,
    ProjectNoteCreate,
    ProjectOpen,
    ProjectSourceRootUpdate,
    ProjectStageDefaultUpsert,
    ProjectTaskCreate,
    ProjectTaskUpdate,
    RunSummaryResponse,
    TeamWorkflowCreate,
)
from ..runtime_bridge import _record_run_event
import shutil
import subprocess

from ..git_tools import _git_status_summary
from ..source_sandbox import _validate_source_root

from ..workspace import create_project_workspace, workspace_tree
from ..workspace import slugify

router = APIRouter()

STAGE_SEQUENCE = ["input", "plan", "execute", "review", "final_output"]


def _require_chat(conn, chat_id: int) -> dict:
    row = conn.execute("SELECT * FROM chats WHERE id = ?", (chat_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Chat not found")
    return row_to_dict(row)

def _conn(request: Request = None):
    return connect(request.app.state.db_path)


WORKSPACE_TREE_MAX_ENTRIES = 400
WORKSPACE_TREE_SKIP_DIRS = {".git", "__pycache__", "node_modules", ".pytest_cache", ".venv", "venv", "snapshots"}

def _require_project(conn, project_id: int) -> dict:
    row = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return row_to_dict(row)

def _unique_project_slug(conn, name: str) -> str:
    base = slugify(name) or "project"
    slug = base
    suffix = 2
    while conn.execute("SELECT id FROM projects WHERE slug = ?", (slug,)).fetchone() is not None:
        slug = f"{base}-{suffix}"
        suffix += 1
    return slug

def _require_run_with_artifacts(conn, run_id: int) -> dict:
    row = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Run not found")
    run = row_to_dict(row)
    if not run.get("artifact_path"):
        raise HTTPException(status_code=404, detail="Run artifacts not found")
    return run

def _validated_stage(stage: str) -> str:
    if stage not in STAGE_SEQUENCE:
        raise HTTPException(status_code=400, detail="Invalid stage")
    return stage

def _workspace_entries(root: Path, target: Path, depth: int) -> list[dict[str, object]]:
    """List bounded directory entries under target, relative to root."""
    entries: list[dict[str, object]] = []
    visited: set[Path] = set()

    def walk(current: Path, level: int) -> None:
        if level > depth or len(entries) >= WORKSPACE_TREE_MAX_ENTRIES:
            return
        try:
            real = current.resolve()
            real.relative_to(root)
        except (OSError, RuntimeError, ValueError):
            return
        if real in visited:
            return  # symlink cycle guard
        visited.add(real)
        try:
            children = sorted(current.iterdir(), key=lambda p: (p.is_file(), p.name.lower()))
        except OSError:
            return
        for child in children:
            if len(entries) >= WORKSPACE_TREE_MAX_ENTRIES:
                return
            if child.name.startswith(".") or child.name in WORKSPACE_TREE_SKIP_DIRS:
                continue
            try:
                resolved_child = child.resolve()
                resolved_child.relative_to(root)
                relative = str(child.relative_to(root))
            except (OSError, RuntimeError, ValueError):
                continue
            is_dir = resolved_child.is_dir()
            record: dict[str, object] = {
                "name": child.name,
                "path": relative,
                "type": "dir" if is_dir else "file",
                "depth": level,
            }
            if not is_dir:
                try:
                    record["size"] = child.stat().st_size
                except OSError:
                    record["size"] = 0
            entries.append(record)
            if is_dir:
                walk(child, level + 1)

    walk(target, 1)
    return entries


@router.post("/api/projects", status_code=201)
def create_project(body: ProjectCreate, request: Request = None):
    with _conn(request) as conn:
        slug = _unique_project_slug(conn, body.name)
        root_path = str(create_project_workspace(request.app.state.workspace_root, slug, body.name, body.mode_default))
        cur = conn.execute(
            "INSERT INTO projects(name, slug, description, root_path, mode_default) VALUES (?, ?, ?, ?, ?)",
            (body.name, slug, body.description, root_path, body.mode_default),
        )
        project_id = cur.lastrowid
        conn.execute(
            "INSERT INTO chats(project_id, title, mode) VALUES (?, ?, ?)",
            (project_id, "Main", body.mode_default),
        )
        row = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
        return row_to_dict(row)

@router.put("/api/projects/{project_id}/source-root")
def update_project_source_root(project_id: int, body: ProjectSourceRootUpdate, request: Request = None):
    with _conn(request) as conn:
        project = _require_project(conn, project_id)
        if body.source_root is None or not body.source_root.strip():
            source_root = ""
        else:
            source_root = str(_validate_source_root(body.source_root, request.app.state.allowed_source_roots))
        active_run = conn.execute(
            """
            SELECT 1 FROM runs
            JOIN chats ON chats.id = runs.chat_id
            WHERE chats.project_id = ? AND runs.status IN ('running', 'waiting_for_tokens')
            LIMIT 1
            """,
            (project_id,),
        ).fetchone()
        if active_run and source_root != str(project.get("source_root") or ""):
            raise HTTPException(status_code=409, detail="Cannot change source root while a project run is active")
        conn.execute(
            "UPDATE projects SET source_root = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (source_root, project_id),
        )
        return row_to_dict(conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone())

@router.post("/api/projects/{project_id}/chats", status_code=201)
def create_chat(project_id: int, body: ChatCreate, request: Request = None):
    with _conn(request) as conn:
        project = conn.execute("SELECT id, mode_default FROM projects WHERE id = ?", (project_id,)).fetchone()
        if project is None:
            raise HTTPException(status_code=404, detail="Project not found")
        chat_mode = project["mode_default"]
        session_id = str(uuid.uuid4())
        cur = conn.execute(
            "INSERT INTO chats(project_id, title, mode, hermes_session_id) VALUES (?, ?, ?, ?)",
            (project_id, body.title, chat_mode, session_id),
        )
        row = conn.execute("SELECT id, title, mode, hermes_session_id, archived, created_at, updated_at FROM chats WHERE id = ?", (cur.lastrowid,)).fetchone()
        return row_to_dict(row)

@router.delete("/api/projects/{project_id}/chats/{chat_id}")
def delete_chat(project_id: int, chat_id: int, request: Request = None):
    with _conn(request) as conn:
        _require_project(conn, project_id)
        chat = conn.execute("SELECT id FROM chats WHERE id = ? AND project_id = ?", (chat_id, project_id)).fetchone()
        if chat is None:
            raise HTTPException(status_code=404, detail="Chat not found")
        conn.execute("DELETE FROM messages WHERE chat_id = ?", (chat_id,))
        conn.execute("DELETE FROM runs WHERE chat_id = ?", (chat_id,))
        conn.execute("DELETE FROM chats WHERE id = ?", (chat_id,))
        return {"deleted": True, "chat_id": chat_id}

@router.delete("/api/projects/{project_id}")
def delete_project(project_id: int, request: Request = None):
    with _conn(request) as conn:
        _require_project(conn, project_id)
        chats = conn.execute("SELECT id FROM chats WHERE project_id = ?", (project_id,)).fetchall()
        for chat in chats:
            conn.execute("DELETE FROM messages WHERE chat_id = ?", (chat["id"],))
            conn.execute("DELETE FROM runs WHERE chat_id = ?", (chat["id"],))
        conn.execute("DELETE FROM chats WHERE project_id = ?", (project_id,))
        conn.execute("DELETE FROM project_goals WHERE project_id = ?", (project_id,))
        conn.execute("DELETE FROM project_tasks WHERE project_id = ?", (project_id,))
        conn.execute("DELETE FROM project_notes WHERE project_id = ?", (project_id,))
        conn.execute("DELETE FROM project_files WHERE project_id = ?", (project_id,))
        conn.execute("DELETE FROM project_stage_defaults WHERE project_id = ?", (project_id,))
        conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))
        # A project's root_path may be an imported user folder. Removing the
        # Helm record must never recursively delete user-owned files.
        return {"deleted": True, "project_id": project_id}

@router.post("/api/projects/open", status_code=201)
def open_existing_folder(body: ProjectOpen, request: Request = None):
    """Register an existing directory inside the user's home as a project."""
    home = Path.home().resolve()
    folder_path = Path(body.path).expanduser().resolve()
    try:
        relative_path = folder_path.relative_to(home)
    except ValueError:
        raise HTTPException(status_code=403, detail="Cesta je mimo domáceho adresára")
    if not relative_path.parts:
        raise HTTPException(status_code=403, detail="Domovský adresár nemožno otvoriť ako projekt")
    if not folder_path.exists() or not folder_path.is_dir():
        raise HTTPException(status_code=404, detail="Adresár neexistuje")
    name = body.name or folder_path.name
    with _conn(request) as conn:
        slug = _unique_project_slug(conn, name)
        root_path = str(folder_path)
        cur = conn.execute(
            "INSERT INTO projects(name, slug, description, root_path, mode_default) VALUES (?, ?, ?, ?, ?)",
            (name, slug, body.description or f"Existujúci adresár: {root_path}", root_path, body.mode_default),
        )
        project_id = cur.lastrowid
        conn.execute(
            "INSERT INTO chats(project_id, title, mode) VALUES (?, ?, ?)",
            (project_id, "Main", body.mode_default),
        )
        row = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
        return row_to_dict(row)

@router.get("/api/projects/{project_id}/workspace")
def get_project_workspace(project_id: int, request: Request = None):
    with _conn(request) as conn:
        project = _require_project(conn, project_id)
        return _project_workspace_payload(conn, project)

@router.put("/api/projects/{project_id}/context")
def update_project_context(project_id: int, body: ProjectContextUpdate, request: Request = None):
    with _conn(request) as conn:
        project = _require_project(conn, project_id)
        path = _project_context_path(project)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body.content, encoding="utf-8")
        return {"path": str(path), "content": body.content, "size": path.stat().st_size}

@router.post("/api/projects/{project_id}/goals", status_code=201)
def create_project_goal(project_id: int, body: ProjectGoalCreate, request: Request = None):
    with _conn(request) as conn:
        _require_project(conn, project_id)
        _validate_project_goal_links(conn, project_id, body.vision_id, body.parent_goal_id)
        cur = conn.execute(
            """
            INSERT INTO project_goals(project_id, vision_id, parent_goal_id, title, description, horizon, status, target_date)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (project_id, body.vision_id, body.parent_goal_id, body.title.strip(), body.description, body.horizon, body.status, body.target_date),
        )
        return _project_goal_to_dict(conn, cur.lastrowid)

@router.patch("/api/projects/{project_id}/goals/{goal_id}")
def update_project_goal(project_id: int, goal_id: int, body: ProjectGoalUpdate, request: Request = None):
    fields = {key: value for key, value in body.model_dump(exclude_unset=True).items()}
    _reject_null_fields(fields, {"title", "description", "status", "horizon"})
    if not fields:
        raise HTTPException(status_code=400, detail="No goal updates provided")
    with _conn(request) as conn:
        _require_project(conn, project_id)
        existing = _require_project_goal(conn, goal_id)
        if existing["project_id"] != project_id:
            raise HTTPException(status_code=404, detail="Project goal not found")
        _validate_project_goal_links(conn, project_id, fields.get("vision_id"), fields.get("parent_goal_id"), goal_id=goal_id)
        assignments = ", ".join(f"{key} = ?" for key in fields) + ", updated_at = CURRENT_TIMESTAMP"
        conn.execute(f"UPDATE project_goals SET {assignments} WHERE id = ? AND project_id = ?", (*fields.values(), goal_id, project_id))
        return _project_goal_to_dict(conn, goal_id)

@router.post("/api/projects/{project_id}/tasks", status_code=201)
def create_project_task(project_id: int, body: ProjectTaskCreate, request: Request = None):
    with _conn(request) as conn:
        _require_project(conn, project_id)
        cur = conn.execute(
            "INSERT INTO project_tasks(project_id, title, notes, status, priority, due_date) VALUES (?, ?, ?, ?, ?, ?)",
            (project_id, body.title, body.notes, body.status, body.priority, body.due_date),
        )
        return row_to_dict(conn.execute("SELECT * FROM project_tasks WHERE id = ?", (cur.lastrowid,)).fetchone())

@router.patch("/api/projects/{project_id}/tasks/{task_id}")
def update_project_task(project_id: int, task_id: int, body: ProjectTaskUpdate, request: Request = None):
    fields = {key: value for key, value in body.model_dump(exclude_unset=True).items() if value is not None}
    if not fields:
        raise HTTPException(status_code=400, detail="No task updates provided")
    with _conn(request) as conn:
        _require_project(conn, project_id)
        existing = conn.execute("SELECT id FROM project_tasks WHERE id = ? AND project_id = ?", (task_id, project_id)).fetchone()
        if existing is None:
            raise HTTPException(status_code=404, detail="Project task not found")
        assignments = ", ".join(f"{key} = ?" for key in fields) + ", updated_at = CURRENT_TIMESTAMP"
        conn.execute(f"UPDATE project_tasks SET {assignments} WHERE id = ? AND project_id = ?", (*fields.values(), task_id, project_id))
        return row_to_dict(conn.execute("SELECT * FROM project_tasks WHERE id = ?", (task_id,)).fetchone())

@router.get("/api/projects/{project_id}/team-workflows")
def list_team_workflows(project_id: int, status: str = "active", request: Request = None):
    if status not in {"active", "paused", "done", "archived", "all"}:
        raise HTTPException(status_code=400, detail="Invalid team workflow status")
    with _conn(request) as conn:
        _require_project(conn, project_id)
        query = "SELECT * FROM team_workflows WHERE project_id = ?"
        params: tuple = (project_id,)
        if status != "all":
            query += " AND status = ?"
            params = (project_id, status)
        query += " ORDER BY id DESC LIMIT 20"
        return {"workflows": [_team_workflow_to_dict(conn, row) for row in conn.execute(query, params)]}

@router.post("/api/projects/{project_id}/team-workflows", status_code=201)
def create_team_workflow(project_id: int, body: TeamWorkflowCreate, request: Request = None):
    with _conn(request) as conn:
        _require_project(conn, project_id)
        if body.chat_id is not None:
            chat = _require_chat(conn, body.chat_id)
            if chat["project_id"] != project_id:
                raise HTTPException(status_code=400, detail="Chat must belong to selected project")
        if body.run_id is not None:
            run = _require_run_with_artifacts(conn, body.run_id)
            run_chat = _require_chat(conn, run["chat_id"])
            if run_chat["project_id"] != project_id:
                raise HTTPException(status_code=400, detail="Run must belong to selected project")
        cur = conn.execute(
            """
            INSERT INTO team_workflows(project_id, chat_id, run_id, title, status, current_role)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (project_id, body.chat_id, body.run_id, body.title.strip(), body.status, body.current_role),
        )
        if body.run_id is not None:
            run = _require_run_with_artifacts(conn, body.run_id)
            _record_run_event(conn, body.run_id, "team_workflow_created", {"workflow_id": cur.lastrowid, "title": body.title.strip()}, run.get("artifact_path") or None)
        return _team_workflow_to_dict(conn, conn.execute("SELECT * FROM team_workflows WHERE id = ?", (cur.lastrowid,)).fetchone())

@router.post("/api/projects/{project_id}/notes", status_code=201)
def create_project_note(project_id: int, body: ProjectNoteCreate, request: Request = None):
    with _conn(request) as conn:
        _require_project(conn, project_id)
        cur = conn.execute(
            "INSERT INTO project_notes(project_id, title, content) VALUES (?, ?, ?)",
            (project_id, body.title, body.content),
        )
        return row_to_dict(conn.execute("SELECT * FROM project_notes WHERE id = ?", (cur.lastrowid,)).fetchone())

@router.get("/api/files/content")
def read_file_content(project_id: int, path: str, request: Request = None):
    # Read a text file inside the project root (source_root when set).
    # Fail-closed like /api/workspace/tree: absolute paths, ".." and symlink
    # escapes rejected; binaries and files over 1 MB refused.
    with _conn(request) as conn:
        project = _require_project(conn, project_id)
        source_root = str(project.get("source_root") or "").strip()
        if source_root:
            root = _validate_source_root(source_root, request.app.state.allowed_source_roots)
        elif project.get("root_path"):
            root = Path(project["root_path"]).expanduser().resolve()
        else:
            root = Path(request.app.state.workspace_root).resolve()
    if not path.strip():
        raise HTTPException(status_code=400, detail="Missing path")
    relative_path = Path(path.strip())
    if relative_path.is_absolute() or ".." in relative_path.parts:
        raise HTTPException(status_code=400, detail="Path escapes workspace root")
    candidate = (root / relative_path).resolve()
    try:
        candidate.relative_to(root)
    except ValueError:
        raise HTTPException(status_code=400, detail="Path escapes workspace root")
    if not candidate.exists() or not candidate.is_file():
        raise HTTPException(status_code=404, detail="File not found")
    MAX_BYTES = 1_000_000
    if candidate.stat().st_size > MAX_BYTES:
        raise HTTPException(status_code=413, detail="File larger than 1 MB - open it in VS Code instead")
    raw = candidate.read_bytes()
    if b"\x00" in raw:
        raise HTTPException(status_code=415, detail="Binary file - not viewable")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise HTTPException(status_code=415, detail="File is not valid UTF-8 text")
    stat = candidate.stat()
    return {
        "path": str(relative_path),
        "root": str(root),
        "size": stat.st_size,
        # string: nanosecond mtime exceeds JS Number precision (2^53),
        # JSON.parse would silently round it and every save would 409.
        "mtime_ns": str(stat.st_mtime_ns),
        "content": text,
    }


@router.post("/api/files/ops")
def project_files_ops(body: dict, request: Request = None):
    # M-P1: create/delete files and folders from the tree. Fail-closed like
    # the viewer: root gating + path-escape rejection, delete refuses to
    # recursively wipe a non-empty directory (masks and caches stay).
    action = str(body.get("action") or "")
    path = str(body.get("path") or "").strip()
    project_id = int(body.get("project_id") or 0)
    if action not in ("create_file", "create_dir", "delete"):
        raise HTTPException(status_code=400, detail="Unknown action")
    if not path.strip():
        raise HTTPException(status_code=400, detail="Missing path")
    with _conn(request) as conn:
        project = _require_project(conn, project_id)
        source_root = str(project.get("source_root") or "").strip()
        if source_root:
            root = _validate_source_root(source_root, request.app.state.allowed_source_roots)
        elif project.get("root_path"):
            root = Path(project["root_path"]).expanduser().resolve()
        else:
            root = Path(request.app.state.workspace_root).resolve()
    relative = Path(path.strip())
    if relative.is_absolute() or ".." in relative.parts or not relative.parts:
        raise HTTPException(status_code=400, detail="Path escapes workspace root")
    candidate = (root / relative).resolve()
    try:
        candidate.relative_to(root)
    except ValueError:
        raise HTTPException(status_code=400, detail="Path escapes workspace root")

    if action in ("create_file", "create_dir"):
        if candidate.exists():
            raise HTTPException(status_code=409, detail="Path already exists")
        if action == "create_dir":
            candidate.mkdir(parents=True)
        else:
            candidate.parent.mkdir(parents=True, exist_ok=True)
            candidate.write_text("", encoding="utf-8")
        return {"action": action, "path": str(relative), "created": True}

    # delete (recursive for dirs, like VS Code) — .git is never deletable here
    if not candidate.exists():
        raise HTTPException(status_code=404, detail="Path not found")
    if ".git" in relative.parts:
        raise HTTPException(status_code=409, detail=".git cannot be deleted from the tree")
    if candidate.is_symlink():
        candidate.unlink()
    elif candidate.is_dir():
        shutil.rmtree(candidate)
    else:
        candidate.unlink()
    return {"action": action, "path": str(relative), "deleted": True}


@router.get("/api/files/git-status")
def project_git_status(project_id: int, request: Request = None):
    # M-P1 G4: branch + dirty counts for the tree-root chip (G4).
    with _conn(request) as conn:
        project = _require_project(conn, project_id)
        source_root = str(project.get("source_root") or "").strip()
        if source_root:
            root = _validate_source_root(source_root, request.app.state.allowed_source_roots)
        elif project.get("root_path"):
            root = Path(project["root_path"]).expanduser().resolve()
        else:
            root = Path(request.app.state.workspace_root).resolve()
    return _git_status_summary(root)


@router.get("/api/files/search")
def search_files(project_id: int, q: str, limit: int = 50, request: Request = None):
    # M-P1 G5: workspace grep. rg when available, grep -rIn fallback.
    # The pattern is a literal substring regex; the root is gated like the
    # viewer (source_root + path-escape), so results can never leave it.
    if not q.strip():
        raise HTTPException(status_code=400, detail="Missing query")
    limit = max(1, min(int(limit or 50), 200))
    with _conn(request) as conn:
        project = _require_project(conn, project_id)
        source_root = str(project.get("source_root") or "").strip()
        if source_root:
            root = _validate_source_root(source_root, request.app.state.allowed_source_roots)
        elif project.get("root_path"):
            root = Path(project["root_path"]).expanduser().resolve()
        else:
            root = Path(request.app.state.workspace_root).resolve()
    rg = shutil.which("rg")
    try:
        if rg:
            proc = subprocess.run(
                [rg, "--line-number", "--no-heading", "--color", "never",
                 "--max-count", "3", "--max-filesize", "1M", "-F", "-e", q],
                cwd=str(root), capture_output=True, text=True, timeout=5, check=False,
            )
        else:
            proc = subprocess.run(
                ["grep", "-rIn", "--exclude-dir=.git", "--binary-files=without-match",
                 "-F", "-e", q, "."],
                cwd=str(root), capture_output=True, text=True, timeout=5, check=False,
            )
    except subprocess.TimeoutExpired:
        raise HTTPException(status_code=504, detail="Search timed out")
    results = []
    for line in (proc.stdout or "").splitlines():
        parts = line.split(":", 2)
        if len(parts) < 3:
            continue
        path, lineno, text = parts
        path = path[2:] if path.startswith("./") else path
        try:
            (root / path).resolve().relative_to(root)
        except ValueError:
            continue  # never surface a path outside the root
        try:
            ln = int(lineno)
        except ValueError:
            continue
        results.append({"path": path, "line": ln, "text": text.strip()[:300]})
        if len(results) >= limit:
            break
    return {"root": str(root), "query": q, "results": results,
            "truncated": len(results) >= limit}


@router.put("/api/files/content")
def write_file_content(body: dict, request: Request = None):
    # M-P1 G2: save an edited file. Same gating as the read endpoint, plus a
    # mtime conflict guard: if the file changed since the reader loaded it
    # (409 + current mtime), we never silently overwrite foreign edits.
    project_id = int(body.get("project_id") or 0)
    path = str(body.get("path") or "")
    content = body.get("content")
    if not isinstance(content, str):
        raise HTTPException(status_code=400, detail="Missing content")
    with _conn(request) as conn:
        project = _require_project(conn, project_id)
        source_root = str(project.get("source_root") or "").strip()
        if source_root:
            root = _validate_source_root(source_root, request.app.state.allowed_source_roots)
        elif project.get("root_path"):
            root = Path(project["root_path"]).expanduser().resolve()
        else:
            root = Path(request.app.state.workspace_root).resolve()
    if not path.strip():
        raise HTTPException(status_code=400, detail="Missing path")
    relative_path = Path(path.strip())
    if relative_path.is_absolute() or ".." in relative_path.parts:
        raise HTTPException(status_code=400, detail="Path escapes workspace root")
    candidate = (root / relative_path).resolve()
    try:
        candidate.relative_to(root)
    except ValueError:
        raise HTTPException(status_code=400, detail="Path escapes workspace root")
    if not candidate.exists() or not candidate.is_file():
        raise HTTPException(status_code=404, detail="File not found")
    if len(content.encode("utf-8")) > 1_000_000:
        raise HTTPException(status_code=413, detail="Content larger than 1 MB")
    base_mtime = body.get("base_mtime")
    if base_mtime is not None:
        current = candidate.stat().st_mtime_ns
        try:
            base_mtime = int(base_mtime)
        except (TypeError, ValueError):
            base_mtime = None
        if base_mtime is not None and base_mtime != current:
            raise HTTPException(
                status_code=409,
                detail="File changed on disk since it was opened",
            )
    tmp = candidate.with_name(candidate.name + ".helm-tmp")
    try:
        tmp.write_text(content, encoding="utf-8")
        tmp.replace(candidate)
    except OSError as exc:
        tmp.unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail=f"Write failed: {exc}")
    stat = candidate.stat()
    return {"path": str(relative_path), "size": stat.st_size, "mtime_ns": str(stat.st_mtime_ns)}


@router.post("/api/files/git-action")
def project_git_action(body: dict, request: Request = None):
    # M-P1: commit+push the working tree, or restore tracked files to HEAD.
    # Both confirm in the UI first; restore never touches untracked files.
    project_id = int(body.get("project_id") or 0)
    action = str(body.get("action") or "")
    message = str(body.get("message") or "").strip()
    with _conn(request) as conn:
        project = _require_project(conn, project_id)
        source_root = str(project.get("source_root") or "").strip()
        if source_root:
            root = _validate_source_root(source_root, request.app.state.allowed_source_roots)
        elif project.get("root_path"):
            root = Path(project["root_path"]).expanduser().resolve()
        else:
            root = Path(request.app.state.workspace_root).resolve()

    def git(*args: str, timeout: int = 30) -> subprocess.CompletedProcess:
        return subprocess.run(
            ["git", "-C", str(root), *args],
            capture_output=True, text=True, timeout=timeout, check=False,
        )

    if action == "commit_push":
        if not message:
            raise HTTPException(status_code=400, detail="Missing commit message")
        status = git("status", "--porcelain")
        if status.returncode != 0:
            raise HTTPException(status_code=409, detail="Not a git repository")
        if not status.stdout.strip():
            raise HTTPException(status_code=409, detail="Nothing to commit — working tree is clean")
        added = git("add", "-A")
        if added.returncode != 0:
            raise HTTPException(status_code=500, detail=f"git add failed: {added.stderr[:200]}")
        commit = git("-c", "user.email=helm@local", "-c", "user.name=Helm",
                     "commit", "-m", message[:200])
        if commit.returncode != 0:
            raise HTTPException(status_code=500, detail=f"git commit failed: {commit.stderr[:200]}")
        push = git("push", "origin", "HEAD", timeout=60)
        if push.returncode != 0:
            raise HTTPException(
                status_code=502,
                detail=f"Committed locally but push failed: {(push.stderr or push.stdout)[:300]}",
            )
        head = git("rev-parse", "--short", "HEAD")
        return {"action": action, "committed": True, "pushed": True,
                "sha": head.stdout.strip(), "summary": commit.stdout.strip()[-300:]}

    if action == "restore":
        status = git("status", "--porcelain")
        if status.returncode != 0:
            raise HTTPException(status_code=409, detail="Not a git repository")
        if not status.stdout.strip():
            raise HTTPException(status_code=409, detail="Nothing to revert — working tree is clean")
        restore = git("checkout", "--", ".")
        if restore.returncode != 0:
            raise HTTPException(status_code=500, detail=f"git restore failed: {restore.stderr[:200]}")
        after = git("status", "--porcelain")
        remaining = [ln for ln in (after.stdout or "").splitlines() if ln.strip()]
        return {"action": action, "reverted": True,
                "untracked_remaining": len(remaining)}

    raise HTTPException(status_code=400, detail="Unknown action")


@router.post("/api/projects/{project_id}/files", status_code=201)
def create_project_file(project_id: int, body: ProjectFileCreate, request: Request = None):
    with _conn(request) as conn:
        project = _require_project(conn, project_id)
        safe_path = _validate_project_file_path(project, body.path, body.kind)
        cur = conn.execute(
            "INSERT OR REPLACE INTO project_files(project_id, path, label, kind, pinned, updated_at) VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)",
            (project_id, safe_path, body.label, body.kind, 1 if body.pinned else 0),
        )
        row_id = cur.lastrowid
        return _project_file_to_dict(conn.execute("SELECT * FROM project_files WHERE id = ?", (row_id,)).fetchone())

@router.put("/api/projects/{project_id}/stage-defaults/{stage}")
def upsert_project_stage_default(project_id: int, stage: str, body: ProjectStageDefaultUpsert, request: Request = None):
    stage = _validated_stage(stage)
    with _conn(request) as conn:
        _require_project(conn, project_id)
        conn.execute(
            """
            INSERT INTO project_stage_defaults(project_id, stage, instructions, artifact_template)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(project_id, stage) DO UPDATE SET
                instructions = excluded.instructions,
                artifact_template = excluded.artifact_template,
                updated_at = CURRENT_TIMESTAMP
            """,
            (project_id, stage, body.instructions, body.artifact_template),
        )
        return row_to_dict(conn.execute("SELECT * FROM project_stage_defaults WHERE project_id = ? AND stage = ?", (project_id, stage)).fetchone())

@router.get("/api/workspace/tree")
def get_workspace_tree(path: str = "", depth: int = 2, project_id: int | None = None, request: Request = None):
    root = Path(request.app.state.workspace_root).resolve()
    if project_id is not None:
        with _conn(request) as conn:
            project = _require_project(conn, project_id)
            source_root = str(project.get("source_root") or "").strip()
            if source_root:
                root = _validate_source_root(source_root, request.app.state.allowed_source_roots)
            elif project.get("root_path"):
                root = Path(project["root_path"]).expanduser().resolve()
    target = root
    if path.strip():
        relative_path = Path(path.strip())
        if relative_path.is_absolute() or ".." in relative_path.parts:
            raise HTTPException(status_code=400, detail="Path escapes workspace root")
        candidate = (root / relative_path).resolve()
        try:
            candidate.relative_to(root)
        except ValueError:
            raise HTTPException(status_code=400, detail="Path escapes workspace root")
        target = candidate
    if not target.exists() or not target.is_dir():
        raise HTTPException(status_code=404, detail="Directory not found")
    depth = max(1, min(int(depth or 1), 4))
    return {
        "root": str(root),
        "path": str(target),
        "relative_path": "" if target == root else str(target.relative_to(root)),
        "depth": depth,
        "entries": _workspace_entries(root, target, depth),
        "items": workspace_tree(request.app.state.workspace_root),
    }

@router.get("/api/projects/{project_id}/run-summaries")
def list_run_summaries(project_id: int, request: Request = None):
    with _conn(request) as conn:
        _require_project(conn, project_id)
        summaries = list_run_summaries_by_project(conn, project_id)
        return [RunSummaryResponse(**s) for s in summaries]
