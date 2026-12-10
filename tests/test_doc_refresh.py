"""Tests for scripts/helm_doc_refresh.py — self-sustaining doc refresh."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from scripts.helm_doc_refresh import normalized_content_hash

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts/helm_doc_refresh.py"


def run_script(*args, env=None, cwd=REPO):
    run_env = os.environ.copy()
    if env:
        run_env.update(env)
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True, text=True, cwd=str(cwd), env=run_env,
    )


def make_refresh_fixture(tmp_path, mirror_state="completed=M23 active=M24"):
    home = tmp_path / "home"
    repo = home / "ObsidianVault" / "helm" / "dev"
    share = home / "ObsidianVault" / "helm" / "ui"
    docs = repo / "docs"
    repo_scripts = repo / "scripts"
    hermes_scripts = home / ".hermes" / "scripts"
    for path in (docs, repo_scripts, share, hermes_scripts):
        path.mkdir(parents=True, exist_ok=True)

    generated_docs = [
        "HELM_CONTEXT.md", "FILE_INDEX.md", "API_INDEX.md",
        "HELM_SYSTEM_MAP.md", "HELM_INDEX_MANIFEST.json",
    ]
    for name in ["CODE_INDEX.md", *generated_docs, "DEV_LIVE_SPLIT.md",
                 "whitepaper_beyond_context_window.md", "helm-live-operations-manual.md"]:
        (docs / name).write_text(f"old {name}\n", encoding="utf-8")
    (repo / "HELM_ROADMAP.md").write_text(
        "<!-- HELM_ROADMAP_STATE completed=M26 active=M27 -->\n", encoding="utf-8"
    )
    (repo_scripts / "generate_code_index.py").write_text(
        """from pathlib import Path
import sys

target = Path(__file__).resolve().parents[1] / "docs" / "CODE_INDEX.md"
if "--check" in sys.argv:
    fresh = target.read_text(encoding="utf-8") == "Generated CODE_INDEX\\n"
    print("OK: fresh" if fresh else "STALE: docs/CODE_INDEX.md")
else:
    target.write_text("Generated CODE_INDEX\\n", encoding="utf-8")
""",
        encoding="utf-8",
    )
    (hermes_scripts / "codebase_index_profile.py").write_text(
        f"""import argparse
from datetime import datetime
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("--docs-dir", required=True)
args, _ = parser.parse_known_args()
for name in {generated_docs!r}:
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    content = "Generated: " + timestamp + "\\nGenerated " + name + "\\nDocs dir: " + str(args.docs_dir) + "\\n"
    (Path(args.docs_dir) / name).write_text(content, encoding="utf-8")
""",
        encoding="utf-8",
    )
    (share / "index.html").write_text("<html></html>\n", encoding="utf-8")
    (share / "helm-roadmap.md").write_text(
        f"<!-- HELM_ROADMAP_STATE {mirror_state} -->\n", encoding="utf-8"
    )
    (share / "helm-roadmap.html").write_text(
        f"<!-- HELM_ROADMAP_STATE {mirror_state} -->\n", encoding="utf-8"
    )
    for name in ["DEV_LIVE_SPLIT.md", "whitepaper_beyond_context_window.md",
                 "helm-live-operations-manual.md"]:
        (share / name).write_text(f"old mirror {name}\n", encoding="utf-8")
    return home, repo, share, {"HOME": str(home)}


def test_dry_run_does_not_modify_files(tmp_path):
    """Dry-run mode must not modify any tracked files."""
    profile_script = Path.home() / ".hermes" / "scripts" / "codebase_index_profile.py"
    if not profile_script.exists():
        pytest.skip("codebase_index_profile.py not present (local-only tooling)")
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


def test_dry_run_reports_drift_without_writing(tmp_path):
    """Dry-run reports stale outputs but keeps the fixture untouched."""
    home, repo, share, env = make_refresh_fixture(tmp_path)
    before = (repo / "docs" / "CODE_INDEX.md").read_text(encoding="utf-8")
    marker_before = (share / "helm-roadmap.md").read_text(encoding="utf-8")

    result = run_script(env=env, cwd=repo)

    assert result.returncode == 0
    assert "DRY-RUN" in result.stdout
    assert "CODE_INDEX.md: would regenerate" in result.stdout
    assert "HELM_CONTEXT.md: would regenerate" in result.stdout
    assert "Roadmap status: stale" in result.stdout
    assert (repo / "docs" / "CODE_INDEX.md").read_text(encoding="utf-8") == before
    assert (share / "helm-roadmap.md").read_text(encoding="utf-8") == marker_before


def test_dry_run_ignores_generated_timestamp_only(tmp_path):
    """Changing generated timestamps alone is not index content drift."""
    _, repo, _, env = make_refresh_fixture(tmp_path)
    names = ["HELM_CONTEXT.md", "FILE_INDEX.md", "API_INDEX.md",
             "HELM_SYSTEM_MAP.md", "HELM_INDEX_MANIFEST.json"]
    for name in names:
        (repo / "docs" / name).write_text(
            "Generated: 2000-01-01 00:00:00\nGenerated " + name
            + "\nDocs dir: " + str(repo / "docs") + "\n",
            encoding="utf-8",
        )

    result = run_script(env=env, cwd=repo)

    assert result.returncode == 0
    for name in names:
        assert f"{name}: unchanged" in result.stdout


def test_normalized_content_hash_ignores_json_generated_at(tmp_path):
    manifest = tmp_path / "manifest.json"
    content = {"generated_at": "2026-10-18T10:00:00Z", "files": ["app/main.py"]}
    manifest.write_text(json.dumps(content, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    first = normalized_content_hash(manifest)

    content["generated_at"] = "2026-10-18T11:00:00Z"
    manifest.write_text(json.dumps(content, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    assert normalized_content_hash(manifest) == first


def test_apply_does_not_rewrite_timestamp_only_indexes(tmp_path):
    """Apply is idempotent when only generator timestamps differ."""
    _, repo, _, env = make_refresh_fixture(tmp_path)
    docs = repo / "docs"
    names = ["HELM_CONTEXT.md", "FILE_INDEX.md", "API_INDEX.md",
             "HELM_SYSTEM_MAP.md", "HELM_INDEX_MANIFEST.json"]
    for name in names:
        (docs / name).write_text(
            "Generated: 2000-01-01 00:00:00\nGenerated " + name
            + "\nDocs dir: " + str(docs) + "\n",
            encoding="utf-8",
        )
    before = {name: (docs / name).read_bytes() for name in names}

    result = run_script("--apply", env=env, cwd=repo)

    assert result.returncode == 0, result.stderr
    assert all(f"{name}: unchanged" in result.stdout for name in names)
    assert {name: (docs / name).read_bytes() for name in names} == before


def test_apply_regenerates_only_fixture_docs_and_mirrors(tmp_path):
    """Apply mode updates the explicitly isolated test roots, never the real vault."""
    home, repo, share, env = make_refresh_fixture(tmp_path)

    result = run_script("--apply", env=env, cwd=repo)

    assert result.returncode == 0, result.stderr
    assert "APPLY" in result.stdout
    assert (repo / "docs" / "CODE_INDEX.md").read_text(encoding="utf-8") == "Generated CODE_INDEX\n"
    for name in ["HELM_CONTEXT.md", "FILE_INDEX.md", "API_INDEX.md",
                 "HELM_SYSTEM_MAP.md", "HELM_INDEX_MANIFEST.json"]:
        assert f"Generated {name}\n" in (repo / "docs" / name).read_text(encoding="utf-8")
    assert "completed=M26 active=M27" in (share / "helm-roadmap.md").read_text(encoding="utf-8")
    assert "completed=M26 active=M27" in (share / "helm-roadmap.html").read_text(encoding="utf-8")


def test_roadmap_staleness_detection(tmp_path):
    """The staleness check catches mirror state drift and accepts synced markers."""
    home, repo, share, env = make_refresh_fixture(tmp_path)
    stale = run_script(env=env, cwd=repo)
    assert "Roadmap status: stale" in stale.stdout

    applied = run_script("--apply", env=env, cwd=repo)
    assert applied.returncode == 0, applied.stderr
    fresh = run_script(env=env, cwd=repo)
    assert "Roadmap status: in sync" in fresh.stdout


def test_roadmap_sync_replaces_every_state_marker(tmp_path):
    """A current first marker must not hide an outdated duplicate marker."""
    _, repo, share, env = make_refresh_fixture(tmp_path)
    current = "<!-- HELM_ROADMAP_STATE completed=M26 active=M27 -->"
    stale = "<!-- HELM_ROADMAP_STATE completed=M23 active=M24 -->"
    target = share / "helm-roadmap.md"
    target.write_text(f"{current}\n{stale}\n", encoding="utf-8")

    dry_run = run_script(env=env, cwd=repo)
    assert "Roadmap status: stale" in dry_run.stdout

    applied = run_script("--apply", env=env, cwd=repo)
    assert applied.returncode == 0, applied.stderr
    text = target.read_text(encoding="utf-8")
    assert text.count(current) == 2
    assert stale not in text
    assert "Roadmap status: in sync" in run_script(env=env, cwd=repo).stdout


def test_apply_propagates_code_index_generator_failure(tmp_path):
    """A failed code-index generator must not be reported as a successful apply."""
    _, repo, _, env = make_refresh_fixture(tmp_path)
    (repo / "scripts" / "generate_code_index.py").write_text(
        "raise SystemExit(17)\n", encoding="utf-8"
    )

    result = run_script("--apply", env=env, cwd=repo)

    assert result.returncode != 0
    assert "CODE_INDEX generator failed (17)" in result.stderr


def test_all_doc_outputs_exist(tmp_path):
    """All generated docs are created under the isolated fixture root."""
    _, repo, _, env = make_refresh_fixture(tmp_path)
    result = run_script("--apply", env=env, cwd=repo)
    assert result.returncode == 0, result.stderr
    docs_dir = repo / "docs"
    for name in ["CODE_INDEX.md", "HELM_CONTEXT.md", "FILE_INDEX.md",
                 "API_INDEX.md", "HELM_SYSTEM_MAP.md", "HELM_INDEX_MANIFEST.json"]:
        assert (docs_dir / name).exists(), f"{name} missing"


def test_bob_share_sync_dry_run(tmp_path):
    """Bob-File-Share sync dry-run must not modify Obsidian files."""
    bob_share = Path.home() / "ObsidianVault" / "helm" / "ui"
    target = bob_share / "DEV_LIVE_SPLIT.md"
    if not target.exists():
        pytest.skip("DEV_LIVE_SPLIT.md not in Bob-File-Share")
    before = target.read_text()
    result = run_script()
    after = target.read_text()
    assert before == after, "Bob-File-Share file was modified in dry-run!"
