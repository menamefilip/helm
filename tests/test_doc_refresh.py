"""Tests for scripts/helm_doc_refresh.py — self-sustaining doc refresh."""

import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path("/home/filip/bob-workspace")
SCRIPT = REPO / "scripts/helm_doc_refresh.py"


def run_script(*args):
    result = subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True, text=True, cwd=str(REPO)
    )
    return result


def test_dry_run_does_not_modify_files(tmp_path):
    """Dry-run mode must not modify any tracked files."""
    # Snapshot current hashes
    docs_dir = REPO / "docs"
    before = {}
    for name in ["CODE_INDEX.md", "HELM_CONTEXT.md", "FILE_INDEX.md",
                 "API_INDEX.md", "HELM_SYSTEM_MAP.md", "HELM_INDEX_MANIFEST.json"]:
        p = docs_dir / name
        if p.exists():
            before[name] = p.read_text()

    result = run_script()

    # After dry-run, files must be unchanged
    for name, content in before.items():
        p = docs_dir / name
        assert p.read_text() == content, f"{name} was modified in dry-run!"

    assert result.returncode == 0
    assert "DRY-RUN" in result.stdout


def test_apply_regenerates_docs(tmp_path):
    """Apply mode regenerates docs without error."""
    result = run_script("--apply")
    assert result.returncode == 0
    assert "APPLY" in result.stdout


def test_roadmap_staleness_detection():
    """The staleness check should detect M23 mention."""
    result = run_script()
    assert "M23 mentioned" in result.stdout
    assert result.returncode == 0


def test_all_doc_outputs_exist():
    """All generated docs must exist after refresh."""
    run_script("--apply")
    docs_dir = REPO / "docs"
    for name in ["CODE_INDEX.md", "HELM_CONTEXT.md", "FILE_INDEX.md",
                 "API_INDEX.md", "HELM_SYSTEM_MAP.md", "HELM_INDEX_MANIFEST.json"]:
        assert (docs_dir / name).exists(), f"{name} missing"


def test_bob_share_sync_dry_run(tmp_path):
    """Bob-File-Share sync dry-run must not modify Obsidian files."""
    bob_share = Path("/home/filip/ObsidianVault/Bob-File-Share")
    target = bob_share / "DEV_LIVE_SPLIT.md"
    if not target.exists():
        pytest.skip("DEV_LIVE_SPLIT.md not in Bob-File-Share")
    before = target.read_text()
    result = run_script()
    after = target.read_text()
    assert before == after, "Bob-File-Share file was modified in dry-run!"
