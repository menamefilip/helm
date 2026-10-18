#!/usr/bin/env python3
"""Backfill tool activity (and run summaries) for runs created before M19.

Why this exists
---------------
`_harvest_runtime_tool_events` used to filter on `tool_calls IS NOT NULL`, but
Hermes records executed tools as role='tool' rows where `tool_calls` is NULL and
the name lives in `tool_name`. That dropped ~96% of real tool activity (live
audit: 358 real calls, 13 recorded).

The data was never lost -- it still sits in the runtime profile's state.db. This
script replays the (now fixed) harvest over existing runs so history is complete
without needing to re-run any agent.

Safety
------
* Idempotent: harvest skips (run_id, external_message_id) pairs already present,
  so running this twice does not duplicate events.
* `--dry-run` (default) copies the DB to a temp file and reports what WOULD
  change, leaving the real DB untouched. This matters because
  `_harvest_runtime_tool_events` commits internally, so a caller-side rollback
  is NOT enough to make a dry run safe.
* Summaries are only created for runs that have none; a human-authored summary
  is never overwritten.

Usage
-----
    python3 scripts/backfill_tool_harvest.py            # dry run
    python3 scripts/backfill_tool_harvest.py --apply    # write
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db import connect  # noqa: E402
from app.main import (  # noqa: E402
    _auto_run_summary,
    _harvest_runtime_tool_events,
    _runtime_state_db_path,
)

DEFAULT_DB = Path(os.getenv("BOB_WORKSPACE_DB", str(Path.home() / "ObsidianVault" / "helm" / "dev" / "data" / "live" / "workspace.db")))


def _tool_count(conn, run_id: int) -> int:
    return conn.execute(
        "SELECT COUNT(*) FROM run_events WHERE run_id = ? AND type = 'tool_activity'",
        (run_id,),
    ).fetchone()[0]


def _has_summary(conn, run_id: int) -> bool:
    return (
        conn.execute("SELECT 1 FROM project_run_summaries WHERE run_id = ?", (run_id,)).fetchone()
        is not None
    )


def _stdout_for(artifact_path: str) -> str:
    """Reconstruct enough of the run result to generate a summary."""
    for name in ("runtime-stdout.log", "output.md"):
        candidate = Path(artifact_path) / name
        if candidate.exists() and candidate.is_file():
            try:
                return candidate.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
    return ""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--apply", action="store_true", help="write changes (default is a dry run)")
    parser.add_argument("--db", default=str(DEFAULT_DB), help="workspace DB path")
    parser.add_argument("--summaries", action="store_true", help="also backfill missing run summaries")
    args = parser.parse_args()

    state_db = _runtime_state_db_path()
    if state_db is None or not Path(state_db).exists():
        print(json.dumps({"error": "runtime state.db not found", "path": str(state_db)}))
        return 1

    db_path = Path(args.db)
    if not db_path.exists():
        print(json.dumps({"error": "workspace db not found", "path": str(db_path)}))
        return 1

    report: list[dict[str, object]] = []
    totals = {"runs": 0, "tools_before": 0, "tools_after": 0, "summaries_created": 0}

    # _harvest_runtime_tool_events commits internally, so a caller-side
    # rollback cannot undo it. For a dry run we therefore work on a throwaway
    # copy and never touch the real database at all.
    temp_dir: tempfile.TemporaryDirectory | None = None
    if args.apply:
        target_db = db_path
    else:
        temp_dir = tempfile.TemporaryDirectory()
        target_db = Path(temp_dir.name) / "dry-run.db"
        shutil.copy2(db_path, target_db)

    with connect(target_db) as conn:
        runs = [
            dict(row)
            for row in conn.execute(
                "SELECT id, status, prompt, artifact_path, chat_id FROM runs "
                "WHERE artifact_path IS NOT NULL AND artifact_path != '' ORDER BY id"
            )
        ]

        for run in runs:
            run_id = run["id"]
            artifact_path = str(run["artifact_path"])
            if not Path(artifact_path).exists():
                report.append({"run": run_id, "skipped": "artifact dir missing"})
                continue

            before = _tool_count(conn, run_id)
            _harvest_runtime_tool_events(conn, run_id, artifact_path)
            after = _tool_count(conn, run_id)

            created_summary = False
            if args.summaries and not _has_summary(conn, run_id):
                stdout = _stdout_for(artifact_path)
                if stdout.strip():
                    _auto_run_summary(conn, run, {"stdout": stdout, "stderr": "", "exit_code": 0, "timed_out": False})
                    created_summary = _has_summary(conn, run_id)

            totals["runs"] += 1
            totals["tools_before"] += before
            totals["tools_after"] += after
            totals["summaries_created"] += 1 if created_summary else 0

            if after != before or created_summary:
                report.append(
                    {
                        "run": run_id,
                        "tools": f"{before} -> {after}",
                        "gained": after - before,
                        "summary_created": created_summary,
                        "prompt": (run["prompt"] or "")[:44],
                    }
                )

        conn.commit()

    if temp_dir is not None:
        temp_dir.cleanup()

    print(json.dumps({"mode": "apply" if args.apply else "dry-run", "totals": totals, "changed": report}, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
