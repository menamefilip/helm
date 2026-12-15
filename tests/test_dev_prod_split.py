"""Tests for the dev/prod split (M23).

Origin: until 2026-08-18 there was exactly one `helm-live.service`, and its
`WorkingDirectory` was the development repo itself. Editing source therefore
changed the code serving Filip; "committing to prod" only recorded an edit that
was already live. The actual split was built in M23.

Current paths after the 2026-12-15 runtime-out-of-vault migration:

  Live  8790  cwd=/home/filip/helm-runtime/live-checkout
             DB=/home/filip/helm-runtime/live/data/workspace.db
  Dev   8791  cwd=/home/filip/ObsidianVault/helm/dev
             DB=/home/filip/helm-runtime/dev/data/workspace.db

These tests pin the properties that make the split real rather than nominal.
They assert on configuration, not on live services, so they pass in CI too.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
UNIT_DIR = Path.home() / ".config" / "systemd" / "user"
LIVE_UNIT = UNIT_DIR / "helm-live.service"
DEV_UNIT = UNIT_DIR / "helm-dev.service"


def _env(unit_text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in unit_text.splitlines():
        m = re.match(r"^Environment=([A-Z_]+)=(.*)$", line.strip())
        if m:
            out[m.group(1)] = m.group(2).strip()
    return out


def _directive(unit_text: str, key: str) -> str | None:
    for line in unit_text.splitlines():
        if line.strip().startswith(f"{key}="):
            return line.split("=", 1)[1].strip()
    return None


def test_shared_ui_root_is_configurable():
    """Dev and Live must be able to serve *different* UI files.

    This was the subtlest hole in the split: `SHARED_UI_ROOT` was hardcoded to
    the Obsidian mirror, so both instances served the identical `app.js`
    regardless of checkout. Any UI change was therefore either live immediately
    or invisible to both -- the split would have looked correct for backend work
    while silently not existing for frontend work.
    """
    source = (REPO / "app" / "main.py").read_text(encoding="utf-8")
    assert "HELM_SHARED_UI_ROOT" in source, (
        "SHARED_UI_ROOT is not env-overridable; dev and live would serve the same UI"
    )
    assert not re.search(
        r'^SHARED_UI_ROOT\s*=\s*Path\(\s*"', source, re.MULTILINE
    ), "SHARED_UI_ROOT is hardcoded again"


def test_shared_ui_root_env_override_is_honoured(monkeypatch, tmp_path):
    """The override must actually change the resolved path, not just exist."""
    monkeypatch.setenv("HELM_SHARED_UI_ROOT", str(tmp_path))
    import importlib

    import app.main as main_mod

    importlib.reload(main_mod)
    try:
        assert main_mod.SHARED_UI_ROOT == tmp_path
        assert main_mod.SHARED_UI == tmp_path / "index.html"
        assert main_mod.SHARED_UI_SCRIPT == tmp_path / "app.js"
    finally:
        monkeypatch.delenv("HELM_SHARED_UI_ROOT", raising=False)
        importlib.reload(main_mod)


def test_live_unit_does_not_serve_the_development_repo():
    """The whole point: editing the dev repo must not change Live's code."""
    if not LIVE_UNIT.exists():
        import pytest

        pytest.skip("helm-live.service not installed on this machine")

    text = LIVE_UNIT.read_text(encoding="utf-8")
    workdir = _directive(text, "WorkingDirectory")
    assert workdir and workdir != str(REPO), (
        f"Live still runs from the development repo ({workdir}); "
        "an edit there changes production immediately"
    )

    env = _env(text)
    ui_root = env.get("HELM_SHARED_UI_ROOT", "")
    assert not ui_root.startswith(str(REPO)), (
        f"Live serves UI from the dev tree ({ui_root})"
    )


def test_live_database_lives_outside_every_git_checkout():
    """`data/` is gitignored, so a `git clean -xfd` would have destroyed history."""
    if not LIVE_UNIT.exists():
        import pytest

        pytest.skip("helm-live.service not installed on this machine")

    db = _env(LIVE_UNIT.read_text(encoding="utf-8")).get("BOB_WORKSPACE_DB", "")
    assert db, "Live has no explicit DB path"
    assert not db.startswith(str(REPO)), (
        f"Live DB sits inside the dev repo ({db}); `git clean -xfd` would delete "
        "real chat history because data/ is gitignored"
    )


def test_dev_and_live_do_not_share_state():
    """Separate ports, DBs, workspace roots -- otherwise runs collide."""
    if not (LIVE_UNIT.exists() and DEV_UNIT.exists()):
        import pytest

        pytest.skip("both helm units required")

    live = LIVE_UNIT.read_text(encoding="utf-8")
    dev = DEV_UNIT.read_text(encoding="utf-8")
    live_env, dev_env = _env(live), _env(dev)

    assert live_env["BOB_WORKSPACE_DB"] != dev_env["BOB_WORKSPACE_DB"]
    assert live_env["HELM_WORKSPACE_ROOT"] != dev_env["HELM_WORKSPACE_ROOT"]
    assert live_env.get("HELM_SHARED_UI_ROOT") != dev_env.get("HELM_SHARED_UI_ROOT")

    live_port = re.search(r"--port\s+(\d+)", live)
    dev_port = re.search(r"--port\s+(\d+)", dev)
    assert live_port and dev_port
    assert live_port.group(1) != dev_port.group(1), "both services on the same port"


def test_deploy_script_exists_and_is_not_a_plain_file_copy():
    """Deploying must be an explicit, reviewable step -- not 'save the file'."""
    script = REPO / "scripts" / "deploy_live.sh"
    assert script.exists(), "no deploy script: deploying Live would be manual guesswork"
    assert script.stat().st_mode & 0o111, "deploy script is not executable"

    body = script.read_text(encoding="utf-8")
    # Matched loosely on purpose: the real command is `git -C "$LIVE_SRC" fetch`.
    assert re.search(r"\bgit\b.*\b(pull|fetch)\b", body), (
        "deploy does not update the live checkout"
    )
    assert "systemctl --user restart helm-live" in body, "deploy does not restart Live"
    assert "sudo" not in body, "helm-live is a user unit; sudo is wrong scope"


def test_deploy_script_refuses_a_dirty_tree_and_backs_up_the_db():
    """Deploying uncommitted work ships something that was never tested.

    And the DB is the only irreplaceable artifact -- code is recoverable from git.
    """
    body = (REPO / "scripts" / "deploy_live.sh").read_text(encoding="utf-8")
    assert "git status --porcelain" in body, "deploy does not check for a dirty tree"
    assert "REFUSING" in body, "deploy does not refuse a dirty tree"
    assert "helm-runtime/backups" in body, "deploy does not back up the live DB"
    assert "backup_sqlite_db.py" in body, "deploy must use SQLite's consistent online backup API"
    assert 'cp -a "$LIVE_DB"' not in body, "copying a live SQLite file can miss WAL data"
    assert "/health" in body, "deploy does not verify Live came back up"


def test_deploy_script_uses_expanded_home_paths():
    body = (REPO / "scripts" / "deploy_live.sh").read_text(encoding="utf-8")
    assert 'DEV_REPO="${HOME}/ObsidianVault/helm/dev"' in body
    assert 'LIVE_SRC="${HOME}/helm-runtime/live-checkout"' in body
    assert 'LIVE_DB="${HOME}/helm-runtime/live/data/workspace.db"' in body
    assert 'BACKUP_DIR="${HOME}/helm-runtime/backups"' in body
    assert '"~/ObsidianVault/' not in body


def test_deploy_script_fetches_current_dev_and_refuses_dirty_live():
    body = (REPO / "scripts" / "deploy_live.sh").read_text(encoding="utf-8")
    assert 'git -C "$LIVE_SRC" status --porcelain' in body
    assert 'REFUSING: live tree is dirty' in body
    assert 'git -C "$LIVE_SRC" fetch --quiet "$DEV_REPO" "$dev_branch"' in body


def test_health_reports_which_environment_it_is():
    """Two identical-looking UIs on 8790/8791 invite acting on the wrong one.

    `HELM_ENV_LABEL` was set in both unit files but read by no code at all -- a
    dead variable that gave a false sense of separation. The API must state which
    instance answered.
    """
    source = (REPO / "app" / "main.py").read_text(encoding="utf-8")
    assert "HELM_ENV_LABEL" in source, "env label is set in systemd but never read"

    from fastapi.testclient import TestClient

    import app.main as main_mod

    with TestClient(main_mod.create_app()) as client:
        payload = client.get("/health").json()

    assert "env" in payload, f"/health does not identify the environment: {payload}"
    assert "label" in payload, f"/health has no human-readable label: {payload}"


def test_dev_ui_is_visually_distinguishable(monkeypatch):
    """A dev badge must be servable, so Filip cannot mistake Dev for Live."""
    import importlib

    monkeypatch.setenv("HELM_ENV", "dev")
    monkeypatch.setenv("HELM_ENV_LABEL", "Helm-Dev")

    import app.main as main_mod

    importlib.reload(main_mod)
    try:
        from fastapi.testclient import TestClient

        with TestClient(main_mod.create_app()) as client:
            payload = client.get("/health").json()
        assert payload["env"] == "dev"
        assert payload["label"] == "Helm-Dev"
    finally:
        monkeypatch.delenv("HELM_ENV", raising=False)
        monkeypatch.delenv("HELM_ENV_LABEL", raising=False)
        importlib.reload(main_mod)
