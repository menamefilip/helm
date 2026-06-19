#!/usr/bin/env python3
"""Sync git-tracked shared UI source to the Obsidian Bob-File-Share target.

Default direction:
  shared-ui/* -> ~/ObsidianVault/Bob-File-Share/*

Use --check to verify tracked files match live files without writing.
Use --pull to refresh tracked source from the live Obsidian files.
"""
from __future__ import annotations

import argparse
import filecmp
import shutil
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
TRACKED_ROOT = REPO_ROOT / "shared-ui"
LIVE_ROOT = Path.home() / "ObsidianVault" / "Bob-File-Share"
SYNC_FILES = ["index.html", "styles.css", "app.js"]


def require_roots() -> None:
    if not TRACKED_ROOT.exists():
        raise SystemExit(f"Missing tracked UI source dir: {TRACKED_ROOT}")
    if not LIVE_ROOT.exists():
        raise SystemExit(f"Missing live UI target dir: {LIVE_ROOT}")


def copy_files(src_root: Path, dst_root: Path) -> None:
    for name in SYNC_FILES:
        src = src_root / name
        if not src.exists():
            raise SystemExit(f"Missing source UI file: {src}")
        dst = dst_root / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        print(f"Synced {src} -> {dst}")


def check_files() -> None:
    diffs: list[str] = []
    for name in SYNC_FILES:
        tracked = TRACKED_ROOT / name
        live = LIVE_ROOT / name
        if not tracked.exists():
            diffs.append(f"missing tracked: {tracked}")
            continue
        if not live.exists():
            diffs.append(f"missing live: {live}")
            continue
        if not filecmp.cmp(tracked, live, shallow=False):
            diffs.append(f"diff: {name}")
    if diffs:
        raise SystemExit("DIFF: shared UI mismatch\n" + "\n".join(diffs))
    print("OK: shared-ui files match live Bob-File-Share files")


def main() -> None:
    parser = argparse.ArgumentParser(description="Sync Helm shared UI files")
    parser.add_argument("--check", action="store_true", help="Only verify that tracked and live files match")
    parser.add_argument("--pull", action="store_true", help="Copy live Obsidian files back into tracked shared-ui source")
    args = parser.parse_args()

    require_roots()
    if args.check:
        check_files()
    elif args.pull:
        copy_files(LIVE_ROOT, TRACKED_ROOT)
    else:
        copy_files(TRACKED_ROOT, LIVE_ROOT)


if __name__ == "__main__":
    main()
