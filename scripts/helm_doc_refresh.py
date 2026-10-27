#!/usr/bin/env python3
"""
helm_doc_refresh.py — self-sustaining doc/index refresh for Helm.

What it does:
1. Regenerates all docs/ indexes (CODE_INDEX, HELM_CONTEXT, FILE_INDEX, API_INDEX, HELM_SYSTEM_MAP, HELM_INDEX_MANIFEST)
2. Refreshes the split/operations mirrors and syncs the M28 state marker into legacy roadmap redirect files; the only active roadmap content lives in `docs/HELM_LIVE_IDE_ROADMAP.md`.
3. Runs --check modes to verify freshness
4. Reports what changed (for cron output / Filip notification)

Safe to run repeatedly (idempotent). Safe to run as a cron job.
Dry-run by default; --apply to actually write/sync.

Why this exists: indexes silently drifted for months (FILE_INDEX 52 days stale,
undercounting app/main.py by 51%). Pre-commit hooks catch source-tree changes,
but UI mirror sync and manual doc updates need a periodic safety net.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from datetime import datetime, timezone

REPO = Path.home() / "ObsidianVault" / "helm" / "dev"
BOB_SHARE = Path.home() / "ObsidianVault" / "helm" / "ui"
HERMES_SCRIPTS = Path.home() / ".hermes" / "scripts"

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


def normalized_content_hash(p: Path) -> str | None:
    """Hash generated docs while ignoring volatile generator timestamps."""
    if not p.exists():
        return None
    text = p.read_text(encoding="utf-8")
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        data = None
    if isinstance(data, dict) and "generated_at" in data:
        data["generated_at"] = "<TIMESTAMP>"
        text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    lines = text.splitlines(keepends=True)
    for index, line in enumerate(lines):
        ending = "\n" if line.endswith("\n") else ""
        body = line[:-1] if ending else line
        if body.startswith("Generated: "):
            value = body.removeprefix("Generated: ")
            try:
                datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
            except ValueError:
                continue
            lines[index] = "Generated: <TIMESTAMP>" + ending
    text = "".join(lines)
    return hashlib.md5(text.encode("utf-8")).hexdigest()


def run(cmd, **kwargs):
    return subprocess.run(cmd, shell=True, capture_output=True, text=True, **kwargs)


def regenerate_code_index(apply: bool = False) -> dict:
    """Regenerate CODE_INDEX in apply mode; report staleness without writing otherwise."""
    target = REPO / "docs/CODE_INDEX.md"
    before = file_hash(target) if target.exists() else None
    check_arg = "" if apply else "--check"
    result = run(f"cd {REPO} && python3 scripts/generate_code_index.py {check_arg}")
    after = file_hash(target) if target.exists() else None
    output = result.stdout.strip() + result.stderr.strip()
    if apply and result.returncode != 0:
        detail = output or f"exit code {result.returncode}"
        raise RuntimeError(f"CODE_INDEX generator failed ({result.returncode}): {detail}")
    changed = before != after
    stale = "STALE" in output.upper() or result.returncode != 0
    action = "regenerated" if apply and changed else "would regenerate" if not apply and stale else "unchanged"
    return {
        "doc": "CODE_INDEX.md",
        "action": action,
        "check_output": output,
    }


def regenerate_project_index(apply: bool = False) -> list:
    """Regenerate project indexes; dry-run compares generated temp outputs to real files."""
    docs_dir = REPO / "docs"
    names = ["HELM_CONTEXT.md", "FILE_INDEX.md", "API_INDEX.md",
             "HELM_SYSTEM_MAP.md", "HELM_INDEX_MANIFEST.json"]
    before_hashes = {name: normalized_content_hash(docs_dir / name) for name in names}

    def generate(target_docs: Path) -> None:
        cmd = (
            f"python3 {HERMES_SCRIPTS}/codebase_index_profile.py "
            f"--root {REPO} "
            f"--project-name HELM "
            f"--docs-dir {target_docs} "
            f"--prefix HELM "
            f"--extra-path {BOB_SHARE}/index.html "
            f"--extra-path {BOB_SHARE}/helm-roadmap.md "
            f"--extra-path {BOB_SHARE}/helm-roadmap.html"
        )
        result = run(cmd)
        if result.returncode != 0:
            detail = (result.stdout + result.stderr).strip()
            raise RuntimeError(f"Project index generator failed ({result.returncode}): {detail}")
        if target_docs.resolve() != docs_dir.resolve():
            temp_prefix = str(target_docs.resolve())
            real_prefix = str(docs_dir.resolve())
            for name in names:
                generated = target_docs / name
                if generated.exists():
                    content = generated.read_text(encoding="utf-8")
                    normalized = content.replace(temp_prefix, real_prefix)
                    if normalized != content:
                        generated.write_text(normalized, encoding="utf-8")

    with tempfile.TemporaryDirectory() as tmp:
        tmp_docs = Path(tmp) / "docs"
        tmp_docs.mkdir()
        for name in [*names, "UI_INDEX.md", "TOKEN_USAGE_OPTIMIZATION.md"]:
            src = docs_dir / name
            if src.exists():
                shutil.copy2(src, tmp_docs / name)
        generate(tmp_docs)
        after_hashes = {name: normalized_content_hash(tmp_docs / name) for name in names}
        for name in names:
            generated = tmp_docs / name
            if not generated.exists():
                raise RuntimeError(f"Project index generator did not produce {name}")
            if apply and before_hashes[name] != after_hashes[name]:
                shutil.copy2(generated, docs_dir / name)

    results = []
    for name in names:
        changed = before_hashes[name] != after_hashes[name]
        action = "regenerated" if apply and changed else "would regenerate" if not apply and changed else "unchanged"
        results.append({"doc": name, "action": action})
    return results


def sync_bob_share(apply: bool = False) -> list:
    """Sync UI mirror copies of repo docs."""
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


ROADMAP_STATE_PATTERN = re.compile(
    r"<!--\s*HELM_ROADMAP_STATE\s+completed=(M[0-9]+(?:\.[0-9]+)?)"
    r"\s+active=(M[0-9]+(?:\.[0-9]+)?|none)\s*-->"
)


def sync_roadmap_state(apply: bool = False) -> dict:
    """Sync the state marker from the legacy root redirect into legacy UI redirect files.

    Current roadmap text and priorities live only in docs/HELM_LIVE_IDE_ROADMAP.md.
    """
    source = REPO / "HELM_ROADMAP.md"
    if not source.exists():
        return {"state": None, "status": "missing legacy roadmap state file", "targets": []}
    source_text = source.read_text(encoding="utf-8")
    source_match = ROADMAP_STATE_PATTERN.search(source_text)
    if not source_match:
        return {"state": None, "status": "missing state marker in legacy roadmap redirect", "targets": []}

    marker = source_match.group(0)
    state = source_match.group(1) + " / " + source_match.group(2)
    target_results = []
    for target in [BOB_SHARE / "helm-roadmap.md", BOB_SHARE / "helm-roadmap.html"]:
        if not target.exists():
            target_results.append({"doc": target.name, "action": "missing"})
            continue
        old_text = target.read_text(encoding="utf-8")
        if ROADMAP_STATE_PATTERN.search(old_text):
            new_text = ROADMAP_STATE_PATTERN.sub(marker, old_text)
        else:
            new_text = marker + "\n" + old_text
        changed = new_text != old_text
        if changed and apply:
            target.write_text(new_text, encoding="utf-8")
        action = "synced" if apply and changed else "would sync" if changed else "in sync"
        target_results.append({"doc": target.name, "action": action})

    status = "stale" if any(item["action"] in {"would sync", "missing"} for item in target_results) else "in sync"
    if apply and status == "stale":
        status = "sync incomplete"
    return {"state": state, "status": status, "targets": target_results}


def check_roadmap_staleness() -> dict:
    """Read-only roadmap marker consistency check."""
    return sync_roadmap_state(apply=False)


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
    print("--- UI mirror sync ---")
    for r in sync_bob_share(apply=apply):
        print(f"  {r['doc']}: {r['action']}")

    # 4. Roadmap marker sync
    print("--- Roadmap state ---")
    rs = sync_roadmap_state(apply=apply)
    for target in rs.get("targets", []):
        print(f"  {target['doc']}: {target['action']}")
    print(f"  State: {rs.get('state')}")
    print(f"  Roadmap status: {rs.get('status')}")

    print()
    print("Done.")


if __name__ == "__main__":
    main()
