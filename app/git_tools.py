"""Git helpers: HEAD, scoped changed files, repo diff payload, undo patch.

Extracted mechanically from app/main.py (no behaviour change)."""
from __future__ import annotations

import subprocess
from pathlib import Path

def _git_head_commit(repo: Path | None = None) -> str:
    """Current HEAD of `repo` (default: Helm app checkout), or '' when unavailable.

    Recorded at run creation so a run's changes can later be diffed against the
    state the run actually started from.
    """
    repo = repo or Path(__file__).resolve().parents[1]
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        if proc.returncode == 0:
            return proc.stdout.strip()
    except Exception:  # pragma: no cover - baseline capture is best-effort
        pass
    return ""


def _git_status_summary(repo: Path) -> dict[str, object]:
    """Branch + dirty-file counts for `repo` (M-P1 G4).

    Best-effort: returns available=False when the directory is not a git
    work tree; never raises (the chip just hides itself).
    """
    try:
        inside = subprocess.run(
            ["git", "-C", str(repo), "rev-parse", "--is-inside-work-tree"],
            capture_output=True, text=True, timeout=10, check=False,
        )
        if inside.returncode != 0 or inside.stdout.strip() != "true":
            return {"available": False}
        branch = subprocess.run(
            ["git", "-C", str(repo), "rev-parse", "--abbrev-ref", "HEAD"],
            capture_output=True, text=True, timeout=10, check=False,
        )
        status = subprocess.run(
            ["git", "-C", str(repo), "status", "--porcelain"],
            capture_output=True, text=True, timeout=15, check=False,
        )
        if status.returncode != 0:
            return {"available": False}
        modified = staged = untracked = 0
        for line in status.stdout.splitlines():
            if len(line) < 3:
                continue
            x, y = line[0], line[1]
            if x == "?" and y == "?":
                untracked += 1
            elif x != " ":
                staged += 1
            else:
                modified += 1
        return {
            "available": True,
            "branch": branch.stdout.strip() if branch.returncode == 0 else "",
            "modified": modified,
            "staged": staged,
            "untracked": untracked,
            "dirty": bool(modified or staged or untracked),
        }
    except Exception:  # pragma: no cover - git is best-effort context
        return {"available": False}


def _run_scoped_changed_files(base_commit: str | None, repo: Path | None = None) -> list[str] | None:
    """Files changed since `base_commit`, or None when it cannot be determined.

    Returning None (rather than an empty list) is deliberate: it distinguishes
    "this run changed nothing" from "we have no idea what this run changed".
    Callers must not present the latter as a file list -- that is how the M19
    backfill ended up attributing the developer's dirty working tree to 10 runs.
    """
    if not base_commit:
        return None
    repo = repo or Path(__file__).resolve().parents[1]
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo), "diff", "--name-only", base_commit],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        if proc.returncode != 0:
            return None
        return [line.strip() for line in proc.stdout.splitlines() if line.strip()]
    except Exception:  # pragma: no cover - diff is best-effort context
        return None


DIFF_MAX_PATCH_BYTES = 40_000
DIFF_PER_FILE_MAX_BYTES = 10_000


def _repo_diff_payload(run_id: int, repo: Path | None = None, scope: str = "repo_working_tree") -> dict[str, object]:
    """Return the CURRENT git working-tree diff for `repo`.

    Scope note: this is repo-wide (`git diff HEAD`), not per-run. Runs do not
    record a base commit, so `run_id` is contextual only and the payload
    reports the resolved `scope` so the UI cannot imply run isolation.
    Never raises: missing git or a non-repo path returns available=False.
    """
    repo = repo or Path(__file__).resolve().parents[1]
    payload: dict[str, object] = {
        "run_id": run_id,
        "repo": str(repo),
        "scope": scope,
        "available": False,
        "files": [],
        "patch": "",
        "truncated": False,
    }
    try:
        inside = subprocess.run(
            ["git", "-C", str(repo), "rev-parse", "--is-inside-work-tree"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        if inside.returncode != 0 or inside.stdout.strip() != "true":
            return payload

        stat = subprocess.run(
            ["git", "-C", str(repo), "diff", "--numstat", "HEAD"],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        files: list[dict[str, object]] = []
        for line in (stat.stdout or "").splitlines():
            parts = line.split("\t")
            if len(parts) != 3:
                continue
            added, removed, path = parts
            files.append(
                {
                    "path": path,
                    "added": int(added) if added.isdigit() else 0,
                    "removed": int(removed) if removed.isdigit() else 0,
                    "patch": "",
                }
            )

        patch = subprocess.run(
            ["git", "-C", str(repo), "diff", "HEAD"],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
        body = patch.stdout or ""
        # Split the unified diff per file so the UI can render inline diff
        # review blocks. Order matches `git diff --numstat` by path.
        chunks: dict[str, str] = {}
        current_path: str | None = None
        current_lines: list[str] = []
        def _flush() -> None:
            if current_path is not None:
                chunks[current_path] = "".join(current_lines)
        for diff_line in body.splitlines(keepends=True):
            if diff_line.startswith("diff --git "):
                _flush()
                current_lines = [diff_line]
                # "diff --git a/<path> b/<path>"
                tokens = diff_line.strip().split()
                current_path = tokens[-1][2:] if tokens and tokens[-1].startswith("b/") else None
            elif current_path is not None:
                current_lines.append(diff_line)
        _flush()
        for entry in files:
            entry_patch = chunks.get(str(entry["path"]), "")
            entry["patch"] = entry_patch[:DIFF_PER_FILE_MAX_BYTES]
        truncated = len(body) > DIFF_MAX_PATCH_BYTES
        payload.update(
            {
                "available": True,
                "files": files,
                "patch": body[:DIFF_MAX_PATCH_BYTES],
                "truncated": truncated,
            }
        )
    except (OSError, subprocess.SubprocessError, ValueError):
        return payload
    return payload


def _undo_run_patch(source_root: Path, base_commit: str) -> dict[str, object]:
    """Reverse-apply (in `source_root`) the diff from base_commit to the
    current working tree. Returns git apply result; never raises."""
    try:
        # --binary --full-index: without them git emits abbreviated index
        # lines and git apply -R fails with "cannot apply binary patch"
        # whenever the range touches a vendored binary (Monaco assets).
        diff = subprocess.run(
            ["git", "-C", str(source_root), "diff", "--binary", "--full-index", base_commit],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
        if diff.returncode != 0 or not (diff.stdout or "").strip():
            return {"exit_code": 1, "stderr": (diff.stderr or "no diff to undo").strip()[:300]}
        applied = subprocess.run(
            ["git", "-C", str(source_root), "apply", "-R", "--whitespace=nowarn", "-"],
            input=diff.stdout,
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
        return {
            "exit_code": applied.returncode,
            "stderr": (applied.stderr or "").strip()[:300],
        }
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        return {"exit_code": 1, "stderr": str(exc)[:300]}
