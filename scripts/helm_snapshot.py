#!/usr/bin/env python3
"""Create local Helm system snapshots before risky changes.

This snapshots the Helm source/API files plus the shared UI mirror into
~/ObsidianVault/helm/dev/snapshots/helm/<timestamp>-<label>/.
It intentionally skips caches, venvs and live runtime DB by default.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from datetime import datetime
from pathlib import Path

BOB_WORKSPACE = Path.home() / "ObsidianVault" / "helm" / "dev"
BOB_SHARE = Path.home() / "ObsidianVault" / "helm" / "ui"
SNAPSHOT_ROOT = BOB_WORKSPACE / "snapshots" / "helm"

INCLUDE_PATHS = [
    BOB_WORKSPACE / "HELM_ROADMAP.md",
    BOB_WORKSPACE / "app",
    BOB_WORKSPACE / "tests",
    BOB_WORKSPACE / "scripts",
    BOB_WORKSPACE / "shared-ui",
    BOB_WORKSPACE / "docs",
    BOB_WORKSPACE / "requirements.txt",
    BOB_WORKSPACE / "pytest.ini",
    BOB_WORKSPACE / "README.md",
    BOB_SHARE / "index.html",
    BOB_SHARE / "helm-roadmap.html",
    BOB_SHARE / "helm-roadmap.md",
    BOB_SHARE / "assets",
]

SKIP_DIR_NAMES = {"__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".git", "node_modules", "venv", ".venv"}


def safe_label(label: str) -> str:
    cleaned = "".join(ch.lower() if ch.isalnum() else "-" for ch in label.strip())
    cleaned = "-".join(part for part in cleaned.split("-") if part)
    return cleaned[:48] or "snapshot"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def should_skip(path: Path) -> bool:
    return any(part in SKIP_DIR_NAMES for part in path.parts)


def copy_path(src: Path, dest_root: Path, files: list[dict[str, object]]) -> None:
    if not src.exists():
        return
    if src.is_file():
        rel = source_relative(src)
        dest = dest_root / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)
        files.append({"source": str(src), "snapshot_path": rel.as_posix(), "size": dest.stat().st_size, "sha256": sha256(dest)})
        return

    for item in sorted(src.rglob("*")):
        if should_skip(item):
            continue
        if item.is_file():
            rel = source_relative(item)
            dest = dest_root / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(item, dest)
            files.append({"source": str(item), "snapshot_path": rel.as_posix(), "size": dest.stat().st_size, "sha256": sha256(dest)})


def source_relative(path: Path) -> Path:
    path = path.resolve()
    if path == BOB_WORKSPACE.resolve() or BOB_WORKSPACE.resolve() in path.parents:
        return Path("helm-dev") / path.relative_to(BOB_WORKSPACE)
    if path == BOB_SHARE.resolve() or BOB_SHARE.resolve() in path.parents:
        return Path("helm-ui") / path.relative_to(BOB_SHARE)
    raise ValueError(f"Path is outside known Helm roots: {path}")


def create_snapshot(label: str) -> Path:
    timestamp = datetime.now().strftime("%Y%m%dT%H%M%S")
    snapshot_dir = SNAPSHOT_ROOT / f"{timestamp}-{safe_label(label)}"
    snapshot_dir.mkdir(parents=True, exist_ok=False)

    files: list[dict[str, object]] = []
    for src in INCLUDE_PATHS:
        copy_path(src, snapshot_dir, files)

    manifest = {
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "label": label,
        "snapshot_dir": str(snapshot_dir),
        "sources": [str(path) for path in INCLUDE_PATHS],
        "file_count": len(files),
        "files": files,
        "restore_note": "Manual restore: copy files from helm-dev/ and helm-ui/ inside this snapshot back to their original roots.",
    }
    (snapshot_dir / "MANIFEST.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (SNAPSHOT_ROOT / "LATEST").write_text(str(snapshot_dir) + "\n", encoding="utf-8")
    return snapshot_dir


def main() -> None:
    parser = argparse.ArgumentParser(description="Create Helm system snapshot")
    parser.add_argument("label", nargs="?", default="manual", help="Human-readable snapshot label")
    args = parser.parse_args()
    snapshot = create_snapshot(args.label)
    manifest = json.loads((snapshot / "MANIFEST.json").read_text(encoding="utf-8"))
    print(json.dumps({"snapshot": str(snapshot), "file_count": manifest["file_count"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
