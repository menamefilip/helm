"""Regression tests: field 409 of 2026-12-28 20:01 (run-loop blocked forever).

Root cause: stopping run 27 killed the runtime worker BEFORE it could
_restore_profile_config(), so per-run docker_volumes/docker_env/cwd stayed
in ~/.hermes/profiles/helmdev-sandbox/config.yaml. The readiness gate then
failed for EVERY future run with
  409 "Runtime is blocked for source-root projects until the configured
       Docker sandbox is verified".
Also: the SSE /api/events/stream generator referenced asyncio without the
import (NameError on every disconnect).
"""
from pathlib import Path

from app.source_sandbox import (
    _source_root_profile_config_path,
    _source_root_sandbox_is_ready,
    _source_root_terminal_config,
    heal_source_root_sandbox_profile,
    sandbox_ready_with_heal,
)

POLLUTED = """terminal:
  backend: docker
  container_persistent: false
  cwd: /workspace
  docker_extra_args: []
  docker_mount_cwd_to_workspace: false
  docker_run_as_host_user: true
  docker_network: false
  docker_persist_across_processes: false
  docker_forward_env: []
  docker_image: helmdev-source-sandbox:m28-1
  docker_volumes: ["/run-artifacts-27:/run-artifacts:rw"]
  docker_env: {"HELM_RUN_ID":"27"}
timezone: ''
"""

CLEAN = """terminal:
  backend: docker
  container_persistent: false
  cwd: auto
  docker_extra_args: []
  docker_mount_cwd_to_workspace: false
  docker_run_as_host_user: true
  docker_network: false
  docker_persist_across_processes: false
  docker_forward_env: []
  docker_image: helmdev-source-sandbox:m28-1
timezone: ''
"""


def _write_profile(monkeypatch, tmp_path, text: str):
    profile = "healtest"
    config_path = tmp_path / "profiles" / profile / "config.yaml"
    config_path.parent.mkdir(parents=True)
    config_path.write_text(text, encoding="utf-8")
    monkeypatch.setattr(
        "app.source_sandbox._source_root_profile_config_path",
        lambda name: config_path,
    )
    return config_path


def test_heal_detects_run_pollution(monkeypatch, tmp_path):
    cfg = _write_profile(monkeypatch, tmp_path, POLLUTED)
    assert "HELM_RUN_ID" in _source_root_terminal_config("healtest")["docker_env"]
    assert heal_source_root_sandbox_profile("healtest", "helmdev-source-sandbox:m28-1") is True
    text = cfg.read_text(encoding="utf-8")
    # run-specific leftovers are gone; base keys survive
    assert "/run-artifacts-27" not in text
    assert "HELM_RUN_ID" not in text
    assert "cwd: auto" in text
    assert "backend: docker" in text
    assert "docker_image: helmdev-source-sandbox:m28-1" in text


def test_heal_is_a_noop_on_a_clean_profile(monkeypatch, tmp_path):
    cfg = _write_profile(monkeypatch, tmp_path, CLEAN)
    before = cfg.read_text(encoding="utf-8")
    assert heal_source_root_sandbox_profile("healtest", "x") is False
    assert cfg.read_text(encoding="utf-8") == before


def test_heal_respects_user_configured_non_run_cwd(monkeypatch, tmp_path):
    """Only a run-polluted profile heals — a custom cwd without run markers
    in volumes/env must not be rewritten."""
    custom = CLEAN.replace("cwd: auto", "cwd: /workspace")
    cfg = _write_profile(monkeypatch, tmp_path, custom)
    assert heal_source_root_sandbox_profile("healtest", "x") is False
    assert "cwd: /workspace" in cfg.read_text(encoding="utf-8")


import shutil
import pytest


@pytest.mark.skipif(
    not shutil.which("docker"),
    reason="readiness gate shells out to docker image inspect",
)
def test_sandbox_ready_with_heal_repairs_then_passes(monkeypatch, tmp_path):
    """End-to-end: polluted profile fails readiness, heals, then passes the
    same gate the run-loop endpoint uses."""
    _write_profile(monkeypatch, tmp_path, POLLUTED)
    image = "helmdev-source-sandbox:m28-1"
    import subprocess

    try:
        subprocess.run(["docker", "image", "inspect", image], capture_output=True, check=True, timeout=15)
    except Exception:
        pytest.skip("sandbox image not available in this environment")
    # gate fails BEFORE heal on a polluted profile
    assert _source_root_sandbox_is_ready("healtest", image) is False
    assert sandbox_ready_with_heal("healtest", image) is True


def test_sse_stream_module_imports_asyncio():
    """core.py's event_generator catches asyncio.CancelledError — a missing
    import made every /api/events/stream disconnect raise NameError."""
    import inspect

    from app.routes import core

    src = inspect.getsource(core)
    assert "import asyncio" in src
    # and the module actually resolves the name
    assert hasattr(core, "asyncio")


def test_real_sandbox_profile_is_run_clean():
    """The live dev profile must not carry leftovers from a stopped run —
    this is exactly what caused the field 409."""
    cfg = _source_root_terminal_config("helmdev-sandbox")
    if not cfg:  # profile absent (CI) — nothing to verify
        return
    assert "HELM_RUN_ID" not in cfg.get("docker_env", "")
    assert "/runs/" not in cfg.get("docker_volumes", "")
