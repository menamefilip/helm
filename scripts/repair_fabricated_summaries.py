#!/usr/bin/env python3
"""Repair summaries corrupted by the M19 backfill.

Two defects, both introduced by `scripts/backfill_tool_harvest.py` on 2026-08-18:

1. **Fabricated `changes`.** `_auto_run_summary` derived `changes` from
   `_repo_diff_payload()`, which ignores `run_id` and shells out to
   `git diff HEAD` on the whole repo. Every backfilled run therefore claimed the
   same files -- whatever happened to be dirty in the working tree at backfill
   time. Those file lists are not evidence about the run.

2. **Summary for a run that never dispatched.** Run 19 has no `runtime_started`
   event and its `output.md` is still the untouched template, so its stored
   summary reads "_TODO: vystup stage._". Summaries are re-injected into later
   prompts as project context, so this fabrication would spread.

This script removes the fabricated parts. It never invents replacements: a
`changes` value that cannot be re-derived from run-scoped evidence becomes the
tool-call count alone, or empty. Tool activity itself is genuine (harvested from
the runtime's own state.db) and is preserved.

Dry run by default. `--apply` writes.

The dry path operates on a COPY of the DB in a temp dir, because the functions
involved commit internally -- a caller-side rollback() arrives too late and
would still mutate live data (this exact mistake shipped in M19).
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

# The signature of the M19 bug: a file list derived from the repo working tree
# rather than from the run. Kept as a literal so we only touch known-bad rows.
FABRICATED_CHANGES_RE = re.compile(r"^\d+ file\(s\): [^|]*")
TOOL_CALLS_RE = re.compile(r"(\d+) tool call\(s\)")


def _has_runtime_started(conn: sqlite3.Connection, run_id: int) -> bool:
    row = conn.execute(
        "SELECT 1 FROM run_events WHERE run_id = ? AND type = 'runtime_started' LIMIT 1",
        (run_id,),
    ).fetchone()
    return row is not None


def _tool_count(conn: sqlite3.Connection, run_id: int) -> int:
    return conn.execute(
        "SELECT COUNT(*) FROM run_events WHERE run_id = ? AND type = 'tool_activity'",
        (run_id,),
    ).fetchone()[0]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--db", default=str(REPO / "data/live/workspace.db"))
    parser.add_argument("--apply", action="store_true", help="write changes (default is a dry run)")
    args = parser.parse_args()

    db_path = Path(args.db).resolve()
    if not db_path.exists():
        print(json.dumps({"error": f"db not found: {db_path}"}))
        return 1

    temp_dir: tempfile.TemporaryDirectory | None = None
    if args.apply:
        target_db = db_path
    else:
        temp_dir = tempfile.TemporaryDirectory()
        target_db = Path(temp_dir.name) / "dry-run.db"
        shutil.copy2(db_path, target_db)

    report: list[dict] = []
    totals = {"changes_stripped": 0, "summaries_deleted": 0, "untouched": 0}

    try:
        conn = sqlite3.connect(target_db)
        conn.row_factory = sqlite3.Row

        rows = conn.execute(
            "SELECT run_id, changes, summary FROM project_run_summaries ORDER BY run_id"
        ).fetchall()

        for row in rows:
            run_id = row["run_id"]
            changes = row["changes"] or ""
            tools = _tool_count(conn, run_id)
            started = _has_runtime_started(conn, run_id)

            # Defect 2: no runtime, no real tool activity -> the whole summary is
            # fabricated from template artifacts. Delete it outright.
            if not started and tools == 0:
                conn.execute("DELETE FROM project_run_summaries WHERE run_id = ?", (run_id,))
                conn.execute(
                    "DELETE FROM run_events WHERE run_id = ? AND type = 'run_summary_generated'",
                    (run_id,),
                )
                totals["summaries_deleted"] += 1
                report.append({"run": run_id, "action": "summary_deleted", "reason": "runtime never started, 0 tools"})
                continue

            # Defect 1: strip the repo-wide file list, keep the genuine tool count.
            if FABRICATED_CHANGES_RE.match(changes):
                match = TOOL_CALLS_RE.search(changes)
                new_changes = f"{match.group(1)} tool call(s)" if match else ""
                conn.execute(
                    "UPDATE project_run_summaries SET changes = ? WHERE run_id = ?",
                    (new_changes, run_id),
                )
                totals["changes_stripped"] += 1
                report.append(
                    {
                        "run": run_id,
                        "action": "changes_stripped",
                        "before": changes[:70],
                        "after": new_changes,
                    }
                )
            else:
                totals["untouched"] += 1

        if args.apply:
            conn.commit()
        conn.close()
    finally:
        if temp_dir is not None:
            temp_dir.cleanup()

    print(json.dumps({"mode": "apply" if args.apply else "dry-run", "db": str(db_path), "totals": totals, "report": report}, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
