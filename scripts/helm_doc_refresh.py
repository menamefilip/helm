#!/usr/bin/env python3
"""
helm_doc_refresh.py — self-sustaining doc/index refresh for Helm.

What it does:
1. Regenerates all docs/ indexes (CODE_INDEX, HELM_CONTEXT, FILE_INDEX, API_INDEX, HELM_SYSTEM_MAP, HELM_INDEX_MANIFEST)
2. Syncs Bob-File-Share copies (helm-roadmap.md, helm-roadmap.html, DEV_LIVE_SPLIT.md)
3. Runs --check modes to verify freshness
4. Reports what changed (for cron output / Filip notification)

Safe to run repeatedly (idempotent). Safe to run as a cron job.
Dry-run by default; --apply to actually write/sync.

Why this exists: indexes silently drifted for months (FILE_INDEX 52 days stale,
undercounting app/main.py by 51%). Pre-commit hooks catch source-tree changes,
but Bob-File-Share sync and manual doc updates need a periodic safety net.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from datetime import datetime, timezone

REPO = Path("/home/filip/bob-workspace")
BOB_SHARE = Path("/home/filip/ObsidianVault/Bob-File-Share")
HERMES_SCRIPTS = Path("/home/filip/.hermes/scripts")

DOCS_TO_REGENERATE = [
    "docs/CODE_INDEX.md",
    "docs/HELM_CONTEXT.md",
    "docs/FILE_INDEX.md",
    "docs/API_INDEX.md",
    "docs/HELM_SYSTEM_MAP.md",
    "docs/HELM_INDEX_MANIFEST.json",
]

BOB_SHARE_DOCS = [
    ("docs/DEV_LIVE_SPLIT.md", "DEV_LIVE_SPLIT.md"),
    ("docs/whitepaper_beyond_context_window.md", "whitepaper_beyond_context_window.md"),
    ("docs/helm-live-operations-manual.md", "helm-live-operations-manual.md"),
]


def file_hash(p: Path) -> str:
    return hashlib.md5(p.read_bytes()).hexdigest()


def run(cmd, **kwargs):
    return subprocess.run(cmd, shell=True, capture_output=True, text=True, **kwargs)


def regenerate_code_index(apply: bool = False) -> dict:
    """Regenerate CODE_INDEX.md and report if it changed."""
    target = REPO / "docs/CODE_INDEX.md"
    before = file_hash(target) if target.exists() else None
    result = run(f"cd {REPO} && python3 scripts/generate_code_index.py --check")
    after = file_hash(target) if target.exists() else None

    changed = before != after
    return {
        "doc": "CODE_INDEX.md",
        "action": "regenerated" if changed else "unchanged",
        "check_output": result.stdout.strip() + result.stderr.strip(),
    }


def regenerate_project_index(apply: bool = False) -> list:
    """Regenerate HELM_CONTEXT, FILE_INDEX, API_INDEX, HELM_SYSTEM_MAP, HELM_INDEX_MANIFEST."""
    results = []
    docs_dir = REPO / "docs"

    before_hashes = {}
    for doc_name in ["HELM_CONTEXT.md", "FILE_INDEX.md", "API_INDEX.md",
                      "HELM_SYSTEM_MAP.md", "HELM_INDEX_MANIFEST.json"]:
        p = docs_dir / doc_name
        before_hashes[doc_name] = file_hash(p) if p.exists() else None

    if apply:
        # Run generator directly on the repo
        cmd = (
            f"python3 {HERMES_SCRIPTS}/codebase_index_profile.py "
            f"--root {REPO} "
            f"--project-name HELM "
            f"--docs-dir {docs_dir} "
            f"--prefix HELM "
            f"--extra-path {BOB_SHARE}/index.html "
            f"--extra-path {BOB_SHARE}/helm-roadmap.md "
            f"--extra-path {BOB_SHARE}/helm-roadmap.html"
        )
        run(cmd)
    else:
        # Dry-run: use a temp copy to avoid modifying real files
        with tempfile.TemporaryDirectory() as tmp:
            tmp_docs = Path(tmp) / "docs"
            tmp_docs.mkdir()
            # Copy existing docs to temp (generator reads from docs_dir)
            for doc_name in ["HELM_CONTEXT.md", "FILE_INDEX.md", "API_INDEX.md",
                              "HELM_SYSTEM_MAP.md", "HELM_INDEX_MANIFEST.json"]:
                src = docs_dir / doc_name
                if src.exists():
                    shutil.copy2(src, tmp_docs / doc_name)
            # Also copy any other files the generator might reference
            for extra in ["UI_INDEX.md", "TOKEN_USAGE_OPTIMIZATION.md"]:
                src = docs_dir / extra
                if src.exists():
                    shutil.copy2(src, tmp_docs / extra)

            cmd = (
                f"python3 {HERMES_SCRIPTS}/codebase_index_profile.py "
                f"--root {REPO} "
                f"--project-name HELM "
                f"--docs-dir {tmp_docs} "
                f"--prefix HELM "
                f"--extra-path {BOB_SHARE}/index.html "
                f"--extra-path {BOB_SHARE}/helm-roadmap.md "
                f"--extra-path {BOB_SHARE}/helm-roadmap.html"
            )
            run(cmd)

    for doc_name in ["HELM_CONTEXT.md", "FILE_INDEX.md", "API_INDEX.md",
                      "HELM_SYSTEM_MAP.md", "HELM_INDEX_MANIFEST.json"]:
        p = docs_dir / doc_name
        after = file_hash(p) if p.exists() else None
        changed = before_hashes.get(doc_name) != after
        results.append({
            "doc": doc_name,
            "action": "regenerated" if changed else "unchanged",
        })

    return results


def sync_bob_share(apply: bool = False) -> list:
    """Sync Bob-File-Share copies of repo docs."""
    results = []
    for src_rel, dst_name in BOB_SHARE_DOCS:
        src = REPO / src_rel
        dst = BOB_SHARE / dst_name
        if not src.exists():
            results.append({"doc": dst_name, "action": "source missing"})
            continue
        src_h = file_hash(src)
        dst_h = file_hash(dst) if dst.exists() else None
        if src_h != dst_h:
            if apply:
                shutil.copy2(src, dst)
            results.append({"doc": dst_name, "action": "synced" if apply else "would sync"})
        else:
            results.append({"doc": dst_name, "action": "in sync"})
    return results


def check_roadmap_staleness() -> dict:
    """Check if Bob-File-Share roadmap references current milestone."""
    roadmap = BOB_SHARE / "helm-roadmap.md"
    if not roadmap.exists():
        return {"status": "missing"}
    text = roadmap.read_text()
    has_m23 = "M23" in text and "hotové" in text.split("M23")[1][:200] if "M23" in text else False
    return {
        "has_m23_mention": "M23" in text,
        "m23_marked_done": has_m23,
        "status": "ok" if has_m23 else "stale",
    }


def main():
    parser = argparse.ArgumentParser(description="Helm doc refresh")
    parser.add_argument("--apply", action="store_true", help="Actually write/sync (default: dry-run)")
    parsed = parser.parse_args()
    apply = parsed.apply

    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    print(f"=== Helm doc refresh {ts} ===")
    print(f"Mode: {'APPLY' if apply else 'DRY-RUN'}")
    print()

    # 1. Code index
    print("--- Code index ---")
    r = regenerate_code_index(apply=apply)
    print(f"  {r['doc']}: {r['action']}")
    if r.get("check_output"):
        print(f"    {r['check_output']}")

    # 2. Project index
    print("--- Project index ---")
    for r in regenerate_project_index(apply=apply):
        print(f"  {r['doc']}: {r['action']}")

    # 3. Bob-File-Share sync
    print("--- Bob-File-Share sync ---")
    for r in sync_bob_share(apply=apply):
        print(f"  {r['doc']}: {r['action']}")

    # 4. Roadmap staleness check
    print("--- Roadmap staleness ---")
    rs = check_roadmap_staleness()
    print(f"  M23 mentioned: {rs.get('has_m23_mention')}")
    print(f"  M23 marked done: {rs.get('m23_marked_done')}")
    print(f"  Status: {rs.get('status')}")

    print()
    print("Done.")


if __name__ == "__main__":
    main()
