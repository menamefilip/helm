#!/usr/bin/env python3
"""Sync git-tracked shared UI source to the Obsidian Helm UI mirror.

Default direction:
  shared-ui/* -> ~/ObsidianVault/helm/ui/*

Use --check to verify tracked files match the mirror without writing.
Use --pull to refresh tracked source from the mirror.
"""
from __future__ import annotations

import argparse
import filecmp
import os
import shutil
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
TRACKED_ROOT = REPO_ROOT / "shared-ui"
# The sandbox runs with HOME=/, so Path.home() resolves to / and the mirror
# vanishes (the runtime agent's acceptance step then fails with
# "Missing UI mirror target dir"). The runtime injects the host path.
MIRROR_ROOT = Path(
    os.environ.get("HELM_UI_MIRROR_ROOT")
    or (Path.home() / "ObsidianVault" / "helm" / "ui")
)
SYNC_FILES = ["index.html", "styles.css", "app.js", "assets/helm-logo.png"]


def require_roots() -> None:
    if not TRACKED_ROOT.exists():
        raise SystemExit(f"Missing tracked UI source dir: {TRACKED_ROOT}")
    if not MIRROR_ROOT.exists():
        raise SystemExit(f"Missing UI mirror target dir: {MIRROR_ROOT}")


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
        live = MIRROR_ROOT / name
        if not tracked.exists():
            diffs.append(f"missing tracked: {tracked}")
            continue
        if not live.exists():
            diffs.append(f"missing mirror: {live}")
            continue
        if not filecmp.cmp(tracked, live, shallow=False):
            diffs.append(f"diff: {name}")
    if diffs:
        raise SystemExit("DIFF: shared UI mismatch\n" + "\n".join(diffs))
    print("OK: shared UI files match helm/ui mirror")


def main() -> None:
    parser = argparse.ArgumentParser(description="Sync Helm shared UI files")
    parser.add_argument("--check", action="store_true", help="Only verify that tracked files match the helm/ui mirror")
    parser.add_argument("--pull", action="store_true", help="Copy helm/ui mirror files back into tracked shared-ui source")
    args = parser.parse_args()

    require_roots()
    if args.check:
        check_files()
    elif args.pull:
        copy_files(MIRROR_ROOT, TRACKED_ROOT)
    else:
        copy_files(TRACKED_ROOT, MIRROR_ROOT)


if __name__ == "__main__":
    main()
