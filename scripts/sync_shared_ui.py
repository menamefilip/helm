#!/usr/bin/env python3
"""Sync git-tracked shared UI source to the Obsidian Bob-File-Share target.

Default direction:
  shared-ui/index.html -> ~/ObsidianVault/Bob-File-Share/index.html

Use --check to verify both files are identical without writing.
Use --pull to refresh the tracked source from the live Obsidian file.
"""
from __future__ import annotations

import argparse
import filecmp
import shutil
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
TRACKED_INDEX = REPO_ROOT / "shared-ui" / "index.html"
LIVE_INDEX = Path.home() / "ObsidianVault" / "Bob-File-Share" / "index.html"


def main() -> None:
    parser = argparse.ArgumentParser(description="Sync Helm shared UI index.html")
    parser.add_argument("--check", action="store_true", help="Only verify that tracked and live files match")
    parser.add_argument("--pull", action="store_true", help="Copy live Obsidian file back into tracked shared-ui source")
    args = parser.parse_args()

    if not TRACKED_INDEX.exists():
        raise SystemExit(f"Missing tracked UI source: {TRACKED_INDEX}")
    if not LIVE_INDEX.exists():
        raise SystemExit(f"Missing live UI target: {LIVE_INDEX}")

    if args.check:
        if filecmp.cmp(TRACKED_INDEX, LIVE_INDEX, shallow=False):
            print("OK: shared-ui/index.html matches live Bob-File-Share/index.html")
            return
        raise SystemExit("DIFF: shared-ui/index.html differs from live Bob-File-Share/index.html")

    if args.pull:
        shutil.copy2(LIVE_INDEX, TRACKED_INDEX)
        print(f"Pulled live UI into {TRACKED_INDEX}")
        return

    shutil.copy2(TRACKED_INDEX, LIVE_INDEX)
    print(f"Synced {TRACKED_INDEX} -> {LIVE_INDEX}")


if __name__ == "__main__":
    main()
