"""Source-root validation and Docker sandbox environment construction.

Extracted mechanically from app/main.py (no behaviour change)."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from collections.abc import Sequence
from pathlib import Path

from fastapi import HTTPException

DEFAULT_SOURCE_ROOT_IMAGE = os.getenv("HELM_SOURCE_ROOT_SANDBOX_IMAGE", "helmdev-source-sandbox:m28-1")
SOURCE_ROOT_CONTAINER_PATH = "/workspace"
SOURCE_ROOT_ARTIFACT_CONTAINER_PATH = "/run-artifacts"


def _validate_source_root(value: str, allowed_roots: Sequence[Path]) -> Path:
    raw = Path(value).expanduser()
    if not raw.is_absolute() or ".." in raw.parts:
        raise HTTPException(status_code=400, detail="Source root must be an absolute, traversal-free path")
    try:
        resolved = raw.resolve(strict=True)
    except (OSError, RuntimeError, ValueError) as exc:
        raise HTTPException(status_code=400, detail="Source root does not resolve to an existing directory") from exc
    if not resolved.is_dir():
        raise HTTPException(status_code=400, detail="Source root must be a directory")
    if resolved not in allowed_roots:
        raise HTTPException(status_code=403, detail="Source root is not allow-listed")
    return resolved


def _source_root_runtime_command(profile_name: str) -> tuple[str, ...]:
    hermes_bin = shutil.which("hermes") or str(Path.home() / ".hermes" / "hermes-agent" / "venv" / "bin" / "hermes")
    return (hermes_bin, "--profile", profile_name, "-t", "file,terminal", "-z")


def _source_root_profile_config_path(profile_name: str) -> Path:
    return Path.home() / ".hermes" / "profiles" / profile_name / "config.yaml"


def _set_profile_terminal_config_values(profile_name: str, values: dict[str, str]) -> str:
    """Write terminal.* keys into the sandbox profile config; return previous file text.

    Hermes CLI bridges config.yaml terminal.* over process env (including
    docker_volumes/docker_env), so per-run volumes/env passed via env are
    silently replaced at CLI startup. The only reliable channel is the
    profile config itself. Caller restores the returned text after the run.
    """
    config_path = _source_root_profile_config_path(profile_name)
    original = config_path.read_text(encoding="utf-8")
    lines = original.splitlines(keepends=True)
    # locate terminal: block (top-level key, no indent)
    start = next((i for i, line in enumerate(lines) if line.rstrip() == "terminal:"), None)
    if start is None:
        raise HTTPException(status_code=500, detail="Sandbox profile config has no terminal section")
    end = next((i for i in range(start + 1, len(lines)) if lines[i] and not lines[i][0].isspace()), len(lines))
    block = lines[start + 1:end]
    for key, value in values.items():
        pattern = re.compile(rf"^  {re.escape(key)}:.*$")
        replacement = f"  {key}: {value}\n"
        for i, line in enumerate(block):
            if pattern.match(line.rstrip("\n")):
                block[i] = replacement
                break
        else:
            block.append(replacement)
    config_path.write_text("".join(lines[:start + 1] + block + lines[end:]), encoding="utf-8")
    return original


def _restore_profile_config(profile_name: str, original_text: str) -> None:
    _source_root_profile_config_path(profile_name).write_text(original_text, encoding="utf-8")


def heal_source_root_sandbox_profile(profile_name: str, image: str) -> bool:
    """Undo per-run terminal.* leftovers a killed runtime worker never restored.

    The bridge writes run-specific docker_volumes/docker_env (and cwd) into
    the sandbox profile for the duration of one run and restores the original
    text afterwards — but a stop/kill or crash skips the restore, and the
    readiness gate then 409s EVERY future run forever (field bug: run 27
    stopped mid-run left HELM_RUN_ID=27 env in the profile). Only run-marked
    values are healed; a non-run cwd the user configured stays untouched.
    Returns True when a repair was applied.
    """
    values = _source_root_terminal_config(profile_name)
    if not values:
        return False
    run_polluted = "/runs/" in values.get("docker_volumes", "") or "HELM_RUN_ID" in values.get("docker_env", "")
    if not run_polluted:
        return False
    config_path = _source_root_profile_config_path(profile_name)
    try:
        lines = config_path.read_text(encoding="utf-8").splitlines(keepends=True)
    except OSError:
        return False
    start = next((i for i, line in enumerate(lines) if line.rstrip() == "terminal:"), None)
    if start is None:
        return False
    end = next((i for i in range(start + 1, len(lines)) if lines[i] and not lines[i][0].isspace()), len(lines))
    block: list[str] = []
    for line in lines[start + 1 : end]:
        stripped = line.strip()
        if stripped.startswith("docker_volumes:"):
            continue  # per-run mount list must vanish entirely (gate: key absent)
        if stripped.startswith("docker_env:"):
            block.append("  docker_env: {}\n")
            continue
        if stripped.startswith("cwd:"):
            block.append("  cwd: auto\n")
            continue
        block.append(line)
    config_path.write_text("".join(lines[: start + 1] + block + lines[end:]), encoding="utf-8")
    return True


def sandbox_ready_with_heal(profile_name: str, image: str) -> bool:
    """Readiness check that self-heals a profile polluted by a killed run."""
    if _source_root_sandbox_is_ready(profile_name, image):
        return True
    if heal_source_root_sandbox_profile(profile_name, image):
        return _source_root_sandbox_is_ready(profile_name, image)
    return False


def _source_root_terminal_config(profile_name: str) -> dict[str, str]:
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", profile_name):
        return {}
    config_path = _source_root_profile_config_path(profile_name)
    values: dict[str, str] = {}
    try:
        with config_path.open("r", encoding="utf-8") as handle:
            in_terminal = False
            for line in handle:
                if not in_terminal:
                    if line.strip() == "terminal:" and not line[:1].isspace():
                        in_terminal = True
                    continue
                if line and not line[0].isspace():
                    break
                match = re.match(r"^  ([A-Za-z0-9_]+):\s*(.*?)\s*$", line)
                if match:
                    values[match.group(1)] = match.group(2).strip().strip("\\\"'")
    except OSError:
        return {}
    return values


def _source_root_sandbox_is_ready(profile_name: str, image: str) -> bool:
    values = _source_root_terminal_config(profile_name)
    if (
        values.get("backend") != "docker"
        or values.get("docker_image") != image
        or values.get("cwd") != "auto"
        or values.get("docker_mount_cwd_to_workspace") != "false"
        or values.get("container_persistent") != "false"
        or values.get("docker_run_as_host_user") != "true"
        or "docker_volumes" in values
        or values.get("docker_network", "false") != "false"
        or values.get("docker_persist_across_processes", "false") != "false"
        or values.get("docker_forward_env", "[]") != "[]"
        or values.get("docker_extra_args", "[]") != "[]"
        or values.get("docker_env", "{}") != "{}"
    ):
        return False
    hermes_bin = shutil.which("hermes") or Path.home() / ".hermes" / "hermes-agent" / "venv" / "bin" / "hermes"
    docker_bin = shutil.which("docker") or "/usr/bin/docker"
    if not Path(hermes_bin).is_file() or not Path(docker_bin).is_file():
        return False
    try:
        result = subprocess.run(
            [str(docker_bin), "image", "inspect", "--format", "{{.Id}}", image],
            capture_output=True,
            text=True,
            timeout=8,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return result.returncode == 0 and bool(result.stdout.strip())


def _validate_run_artifact_root(artifact_path: str | Path, workspace_root: str | Path) -> Path:
    runs_root = (Path(workspace_root).expanduser().resolve(strict=True) / "runs").resolve(strict=True)
    try:
        candidate = Path(artifact_path).expanduser().resolve(strict=True)
        candidate.relative_to(runs_root)
    except (OSError, RuntimeError, ValueError) as exc:
        raise HTTPException(status_code=409, detail="Run artifacts are outside the managed runs root") from exc
    if not candidate.is_dir():
        raise HTTPException(status_code=409, detail="Run artifact root is not a directory")
    return candidate


def _source_root_sandbox_environment(
    run: dict,
    source_root: Path,
    artifact_root: Path,
) -> dict[str, str]:
    volumes = [
        f"{source_root}:{SOURCE_ROOT_CONTAINER_PATH}:rw",
        f"{source_root}:{source_root}:rw",
    ]
    # The UI mirror is part of the acceptance loop (sync_shared_ui.py): with
    # HOME=/ inside the container Path.home() resolves to /, so the mirror is
    # expected at /ObsidianVault/helm/ui — mount the real host mirror there,
    # otherwise every runtime commit fails its sync step (field run 32).
    host_mirror = Path.home() / "ObsidianVault" / "helm" / "ui"
    if host_mirror.is_dir():
        volumes.append(f"{host_mirror}:/ObsidianVault/helm/ui:rw")
    for relative, container_relative in ((".git", ".git"), ("data", "data")):
        host_path = source_root / relative
        if not host_path.exists():
            continue
        try:
            resolved = host_path.resolve(strict=True)
            resolved.relative_to(source_root)
        except (OSError, RuntimeError, ValueError):
            continue
        if resolved.is_dir():
            # .git must be WRITABLE: the field runs (27, 30) both ended with
            # "commit neprešiel — .git read-only", forcing a manual commit by
            # the parent session for every run. The source root itself is rw,
            # so hiding .git rw gains nothing — it only breaks `git commit`.
            mode = "ro" if relative == "data" else "rw"
            volumes.extend([
                f"{resolved}:{SOURCE_ROOT_CONTAINER_PATH}/{container_relative}:{mode}",
                f"{resolved}:{source_root / relative}:{mode}",
            ])
    volumes.extend([
        f"{artifact_root}:{SOURCE_ROOT_ARTIFACT_CONTAINER_PATH}:rw",
        f"{artifact_root}:{artifact_root}:rw",
    ])
    container_env = {
        "GIT_OPTIONAL_LOCKS": "0",
        "HELM_RUN_ID": str(run["id"]),
        "HELM_RUN_MODE": str(run.get("mode") or "work"),
        "HELM_ARTIFACT_PATH": str(artifact_root),
        "HELM_INPUT_PATH": str(artifact_root / "input.md"),
        "HELM_RUN_CONTRACT_PATH": str(artifact_root / "run-contract.md"),
        "HELM_RUNTIME_EVENTS_JSONL": str(artifact_root / "runtime-events.jsonl"),
        "HELM_SOURCE_ROOT": SOURCE_ROOT_CONTAINER_PATH,
        "HELM_ARTIFACT_CONTAINER_PATH": SOURCE_ROOT_ARTIFACT_CONTAINER_PATH,
    }
    return {
        "TERMINAL_ENV": "docker",
        "TERMINAL_CWD": SOURCE_ROOT_CONTAINER_PATH,
        "TERMINAL_DOCKER_IMAGE": DEFAULT_SOURCE_ROOT_IMAGE,
        "TERMINAL_DOCKER_VOLUMES": json.dumps(volumes, separators=(",", ":")),
        "TERMINAL_DOCKER_NETWORK": "false",
        "TERMINAL_DOCKER_MOUNT_CWD_TO_WORKSPACE": "false",
        "TERMINAL_DOCKER_PERSIST_ACROSS_PROCESSES": "false",
        "TERMINAL_DOCKER_RUN_AS_HOST_USER": "true",
        "TERMINAL_CONTAINER_PERSISTENT": "false",
        "TERMINAL_CONTAINER_CPU": "1",
        "TERMINAL_CONTAINER_MEMORY": "1024",
        "TERMINAL_TIMEOUT": "180",
        "TERMINAL_LIFETIME_SECONDS": "1800",
        # Pin every other TERMINAL_DOCKER_* knob Hermes reads: os.environ.copy()
        # would otherwise let a polluted parent env widen the sandbox
        # (extra docker args, extra mounts, forwarded host env, shared containers).
        "TERMINAL_DOCKER_FORWARD_ENV": "[]",
        "TERMINAL_DOCKER_EXTRA_ARGS": "[]",
        "TERMINAL_DOCKER_SHARED_CONTAINER_KEY": "",
        "TERMINAL_DOCKER_SHM_SIZE": "64m",
        "TERMINAL_DOCKER_ENV": json.dumps(container_env, separators=(",", ":")),
    }
