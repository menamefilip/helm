"""Runtime bridge extracted mechanically from app/main.py.

No behaviour change: main.py re-exports the public underscore names used by
tests and scripts. The module uses explicit imports for its dependencies."""
from __future__ import annotations

import json
import logging
import os
import re
import sqlite3
import subprocess
import tempfile
import threading
import time
from collections.abc import Sequence
from pathlib import Path

from fastapi import HTTPException

from .db import connect, create_or_update_run_summary, get_run_summary, row_to_dict
from .git_tools import _run_scoped_changed_files
from .sse import sse_broadcaster
from .source_sandbox import (
    DEFAULT_SOURCE_ROOT_IMAGE,
    _restore_profile_config,
    _set_profile_terminal_config_values,
    _source_root_sandbox_environment,
    sandbox_ready_with_heal,
    _validate_run_artifact_root,
    _validate_source_root,
)
from .workspace import append_event

logger = logging.getLogger("helm")

# Live runtime subprocesses by run_id, so POST /api/runs/{id}/stop can kill them.
_active_processes: dict[int, subprocess.Popen] = {}
_active_processes_lock = threading.Lock()
_cancel_requested: set[int] = set()
_RUNTIME_PIDFILE = str(Path(tempfile.gettempdir()) / "helm-runtime-{run_id}.pid")


def _register_active_process(run_id: int, proc: subprocess.Popen) -> None:
    with _active_processes_lock:
        _active_processes[int(run_id)] = proc
    # Persist the pid on disk: uvicorn --reload replaces this module (any repo
    # edit wipes _active_processes), and the stop endpoint must still find and
    # kill the runtime child afterwards.
    try:
        Path(_RUNTIME_PIDFILE.format(run_id=int(run_id))).write_text(str(proc.pid), encoding="utf-8")
    except OSError:
        pass


def runtime_process_pid(run_id: int) -> int | None:
    """Pid recorded at spawn; survives a server reload (unlike _active_processes)."""
    try:
        raw = Path(_RUNTIME_PIDFILE.format(run_id=int(run_id))).read_text(encoding="utf-8").strip()
    except OSError:
        return None
    try:
        return int(raw)
    except ValueError:
        return None


def _pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _unregister_active_process(run_id: int) -> None:
    with _active_processes_lock:
        _active_processes.pop(int(run_id), None)


def _kill_process_group(proc: subprocess.Popen, sig: int) -> bool:
    try:
        pgid = os.getpgid(proc.pid)
        if pgid == os.getpgid(os.getpid()):
            # NEVER kill our own process group: without start_new_session the
            # child inherits the server's group and killpg would SIGTERM the
            # whole Helm service (field bug 2026-12-28: stopping a run killed
            # uvicorn itself — page froze for 90s).
            os.kill(proc.pid, sig)
            return True
        os.killpg(pgid, sig)
        return True
    except (ProcessLookupError, PermissionError, OSError):
        try:
            proc.send_signal(sig)
            return True
        except OSError:
            return False


def stop_run_process(run_id: int) -> bool:
    """Terminate the runtime subprocess (and its process group) for a run."""
    import signal as _signal

    with _active_processes_lock:
        proc = _active_processes.get(int(run_id))
    if proc is None:
        # The in-memory handle is lost after a uvicorn --reload (any edit under
        # the repo wipes it). Fall back to the pidfile written at spawn and
        # verify ownership via cmdline before killing: the pid must belong to
        # a process whose cmdline references this run's artifact dir
        # (dirs are named *-{run_id:04d}-*).
        pid = runtime_process_pid(run_id)
        if pid is None or not _pid_alive(pid):
            return False
        try:
            cmd = Path(f"/proc/{pid}/cmdline").read_bytes().decode("utf-8", "replace")
        except OSError:
            return False
        if f"-{int(run_id):04d}-" not in cmd:
            # pid recycled by an unrelated process — never kill it
            return False
        with _active_processes_lock:
            _cancel_requested.add(int(run_id))
        pgid = os.getpgid(pid)
        own_pgid = os.getpgid(os.getpid())
        if pgid == own_pgid:
            # pidfile fallback when the server reloaded: if the target shares
            # OUR group, killpg would take the service down with it — kill only
            # the process itself.
            def _signal_target(sig: int) -> None:
                os.kill(pid, sig)
        else:
            def _signal_target(sig: int) -> None:
                os.killpg(pgid, sig)
        try:
            _signal_target(_signal.SIGTERM)
        except OSError:
            return False
        for _ in range(10):
            if not _pid_alive(pid):
                return True
            time.sleep(0.5)
        try:
            _signal_target(_signal.SIGKILL)
        except OSError:
            pass
        return True
    if proc.poll() is not None:
        return False
    with _active_processes_lock:
        _cancel_requested.add(int(run_id))
    stopped = _kill_process_group(proc, _signal.SIGTERM)
    if not stopped:
        return False
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        _kill_process_group(proc, _signal.SIGKILL)
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            pass
    # SIGTERM to the group leader alone does not stop Hermes' docker-backed
    # terminal sandbox: the agent CLI can survive and keep calling tools.
    # Kill only the sandbox container(s) created for THIS run (matched by
    # the run artifact mount), never every container of the profile.
    try:
        ids = subprocess.run(
            ["docker", "ps", "-q", "--filter", "label=hermes-profile=helmdev-sandbox"],
            capture_output=True, text=True, timeout=10, check=False,
        ).stdout.split()
        for cid in ids:
            mounts = subprocess.run(
                ["docker", "inspect", "-f", "{{range .Mounts}}{{.Source}} {{end}}", cid],
                capture_output=True, text=True, timeout=10, check=False,
            ).stdout
            # Only kill containers mounting a run artifact dir of this run
            # (source contains the run id in its path via artifact root is
            # unreliable here, so fall back to label/profile kill only when
            # the process group kill already failed).
            if str(run_id) in mounts:
                subprocess.run(["docker", "kill", cid], capture_output=True, timeout=10, check=False)
    except (OSError, subprocess.SubprocessError):
        pass
    return True


STAGE_SEQUENCE = ["input", "plan", "execute", "review", "final_output"]


STAGE_LABELS = {
    "input": "Input",
    "plan": "Plan",
    "execute": "Execute",
    "review": "Review",
    "final_output": "Final output",
}


TEST_RESULT_PATTERNS = (
    re.compile(r"\b(\d+)\s+passed(?:[^\n]*?\b(\d+)\s+failed)?[^\n]*", re.IGNORECASE),
    re.compile(r"\bTests?:\s*(\d+)\s+passed[^\n]*", re.IGNORECASE),
    re.compile(r"\bok\s+(\d+)\s+tests?\b[^\n]*", re.IGNORECASE),
)


_SUMMARY_NEXT_HINTS = re.compile(
    r"^\s*(?:next steps?|next|todo|remaining|ďalšie kroky|next actions?)\s*[:\-]\s*(.+)$",
    re.IGNORECASE | re.MULTILINE,
)


_TEST_FAILURE_RE = re.compile(r"\b(\d+)\s+failed\b", re.IGNORECASE)

# pytest short summary lines: "FAILED tests/test_x.py::test_y - AssertionError"
_FAILED_LINE_RE = re.compile(r"^FAILED\s+(\S+)", re.MULTILINE)


_ERROR_MARKERS = re.compile(
    r"(?i)\b(traceback \(most recent call last\)|fatal error|unhandled exception)\b"
)


_EXTERNAL_ACTION_RE = re.compile(
    r"(?i)\b(?:POST|PUT|DELETE|PATCH)\s+https?://"
    r"|\bgit\s+push\b"
    r"|\bcurl\b[^\n]*\bhttps?://"
    r"|\bsend_message\b|\bpublish\b|\bdeploy(?:ed|ing)?\s+to\s+prod"
)


RUNTIME_EVENT_TYPES = {"thought_summary", "reasoning_summary", "plan_note", "tool_call", "tool_activity", "verification", "result"}


TOOL_HARVEST_MAX_ROWS = 400


TOKEN_EXHAUSTION_PATTERNS = (
    "rate_limit",
    "rate limit",
    "429",
    "quota exceeded",
    "quota_exceeded",
    "too many requests",
    "token limit",
    "context_length_exceeded",
    "context length exceeded",
    "maximum context length",
    "insufficient_quota",
    "insufficient quota",
)


_TOOL_HARVEST_LOCK = threading.Lock()
TOOL_SUMMARY_ARG_KEYS = ("path", "command", "pattern", "file_path", "url", "query", "goal")
TOOL_SUMMARY_REDACT_KEYS = frozenset({"command", "url", "query", "goal"})


def _record_run_event(conn, run_id: int, event_type: str, payload: dict, artifact_path: str | None = None) -> None:
    conn.execute(
        "INSERT INTO run_events(run_id, type, payload_json) VALUES (?, ?, ?)",
        (run_id, event_type, json.dumps(payload, ensure_ascii=False)),
    )
    if artifact_path:
        append_event(artifact_path, event_type, payload)


def _seconds_from_now_iso(seconds: int) -> str:
    from datetime import datetime, timedelta, timezone
    return (datetime.now(timezone.utc) + timedelta(seconds=seconds)).isoformat()


def _matched_token_pattern(result: dict[str, object]) -> str:
    stderr = str(result.get("stderr") or "").lower()
    stdout = str(result.get("stdout") or "").lower()
    combined = stderr + "\n" + stdout
    for pattern in TOKEN_EXHAUSTION_PATTERNS:
        if pattern in combined:
            return pattern
    return "unknown"


def _is_token_exhaustion_error(result: dict[str, object]) -> bool:
    """Detect whether a runtime result looks like a token/quota exhaustion failure."""
    if result.get("exit_code") == 0:
        return False
    stderr = str(result.get("stderr") or "").lower()
    stdout = str(result.get("stdout") or "").lower()
    combined = stderr + "\n" + stdout
    return any(pattern in combined for pattern in TOKEN_EXHAUSTION_PATTERNS)


def _run_source_root(conn, run: dict) -> Path | None:
    """Project source root for a run, or None (app checkout default)."""
    row = conn.execute(
        """
        SELECT projects.source_root
        FROM projects JOIN chats ON chats.project_id = projects.id
        WHERE chats.id = ?
        """,
        (run.get("chat_id"),),
    ).fetchone()
    raw = str(dict(row)["source_root"] or "").strip() if row else ""
    return Path(raw).expanduser().resolve() if raw else None


def _get_token_refresh_seconds(default: int = 60) -> int:
    """Seconds to wait before attempting a token-refresh retry."""
    raw = os.getenv("HELM_TOKEN_REFRESH_SECONDS", str(default))
    try:
        value = int(raw)
    except (TypeError, ValueError):
        return default
    return max(10, min(value, 3600))


def _runtime_state_db_path() -> Path | None:
    """Resolve the runtime agent's own session DB.

    Helm harvests real tool activity from here instead of depending on the
    runtime agent voluntarily appending events to runtime-events.jsonl.
    """
    explicit = os.getenv("HELM_RUNTIME_STATE_DB", "").strip()
    if explicit:
        candidate = Path(explicit)
        return candidate if candidate.exists() else None
    default = Path.home() / ".hermes" / "profiles" / "helmdev" / "state.db"
    sandbox = Path.home() / ".hermes" / "profiles" / "helmdev-sandbox" / "state.db"
    if sandbox.exists():
        return sandbox
    return default if default.exists() else None


def _tool_call_summary(name: str, arguments: object) -> str:
    """Build a short, secret-scrubbed one-line summary for a tool call."""
    args: dict = {}
    if isinstance(arguments, dict):
        args = arguments
    elif isinstance(arguments, str) and arguments.strip():
        try:
            parsed = json.loads(arguments)
            if isinstance(parsed, dict):
                args = parsed
        except json.JSONDecodeError:
            return _scrub_secrets(arguments[:120])
    for key in TOOL_SUMMARY_ARG_KEYS:
        value = args.get(key)
        if isinstance(value, str) and value.strip():
            text = value.strip()[:120]
            if key in TOOL_SUMMARY_REDACT_KEYS:
                text = _scrub_secrets(text)
            return f"{key}={text}"
    return name


def _scrub_secrets(value: str) -> str:
    """Mask secret-looking substrings while keeping the text useful to read."""
    scrubbed = re.sub(
        r"\b(sk|pk|gsk|ghp|xoxb|xoxp|hf)[-_][A-Za-z0-9_\-]{6,}",
        "<redacted>",
        value,
    )
    scrubbed = re.sub(
        r"(?i)\b(authorization|bearer|api[-_]?key|token|secret|password|passwd)\b"
        r"(\s*[:=]\s*|\s+)(\"|')?[^\s\"']{4,}",
        r"\1\2<redacted>",
        scrubbed,
    )
    scrubbed = re.sub(
        r"(?i)([?&](?:token|key|api_key|access_token|secret)=)[^&\s]+",
        r"\1<redacted>",
        scrubbed,
    )
    return scrubbed


def _start_runtime_bridge_background(
    conn,
    db_path: str | Path,
    run: dict,
    command: Sequence[str],
    timeout_seconds: int,
    *,
    workspace_root: str | Path,
    allowed_source_roots: Sequence[Path],
    source_root_sandbox_ready: bool | None,
    source_root_runtime_command: Sequence[str],
    source_root_profile: str,
    source_root_image: str,
) -> dict[str, object]:
    run_id = run["id"]
    project = conn.execute(
        """
        SELECT projects.source_root
        FROM projects JOIN chats ON chats.project_id = projects.id
        WHERE chats.id = ?
        """,
        (run["chat_id"],),
    ).fetchone()
    source_root = ""
    if project and str(project["source_root"] or "").strip():
        source_root = str(_validate_source_root(str(project["source_root"]), allowed_source_roots))
        ready = source_root_sandbox_ready
        if ready is None:
            ready = sandbox_ready_with_heal(source_root_profile, source_root_image)
        if not ready:
            raise HTTPException(
                status_code=409,
                detail="Runtime is blocked for source-root projects until the configured Docker sandbox is verified",
            )
        if not source_root_runtime_command:
            raise HTTPException(status_code=409, detail="No sandbox runtime command is configured for source-root projects")
        _validate_run_artifact_root(run["artifact_path"], workspace_root)
        command = source_root_runtime_command
    status = str(run.get("status") or "").lower()
    if status == "running":
        raise HTTPException(status_code=409, detail="Runtime is already running for this run")
    if status in {"review", "completed", "approved"}:
        raise HTTPException(status_code=409, detail="Run runtime has already completed or the run is finalized")
    artifact_path = Path(run["artifact_path"])
    conn.execute(
        "UPDATE runs SET status = ?, current_stage = ?, stage_status = ?, error = NULL WHERE id = ?",
        ("running", "execute", "active", run_id),
    )
    _record_run_event(
        conn,
        run_id,
        "runtime_started",
        {"command": command[0], "command_argv": list(command), "timeout_seconds": timeout_seconds, "stage": "execute", "background": True},
        str(artifact_path),
    )
    _record_run_event(conn, run_id, "stage_started", {"stage": "execute", "label": STAGE_LABELS["execute"]}, str(artifact_path))
    conn.commit()

    worker = threading.Thread(
        target=_run_runtime_bridge_worker,
        args=(Path(db_path), run_id, list(command), timeout_seconds, str(workspace_root), source_root, tuple(allowed_source_roots)),
        daemon=True,
        name=f"helm-runtime-{run_id}",
    )
    worker.start()
    return {"started": True, "background": True, "run_id": run_id, "timeout_seconds": timeout_seconds}


def _run_runtime_bridge_worker(
    db_path: Path,
    run_id: int,
    command: Sequence[str],
    timeout_seconds: int,
    workspace_root: str,
    source_root: str,
    allowed_source_roots: Sequence[Path],
) -> None:
    with connect(db_path) as conn:
        row = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
        if row is None:
            return
        run = row_to_dict(row)
        if str(run.get("status") or "").lower() != "running":
            return
        result = _execute_runtime_process(
            run,
            command,
            timeout_seconds,
            workspace_root=workspace_root,
            source_root=source_root,
            allowed_source_roots=allowed_source_roots,
        )
        _finalize_runtime_bridge(conn, run, result)


def _runtime_launcher_prompt(input_path: Path, source_root: str = "") -> str:
    plan_path = input_path.parent / "plan.md"
    prompt = (
        "You are Bob running inside Helm. Before answering, read the complete Helm runtime input "
        f"from `HELM_INPUT_PATH` (`{input_path}`) and follow that file as the source of truth. "
        "It contains the user prompt, project context, context navigation maps (including HELM_SYSTEM_MAP), "
        "hybrid retrieved source chunks, file/API/UI indexes, token/chunking rules, workflow governance, runtime contracts, and policies. "
        "Append safe progress events to HELM_RUNTIME_EVENTS_JSONL (thought_summary/tool_activity/verification/result) when useful; never raw chain-of-thought. "
        f"Plan: `{plan_path}` (sandbox `/run-artifacts/plan.md`) — tick `- [ ]` to `- [x]` as steps finish, live not at end; console renders it. "
        "Do not rely only on this launcher prompt."
    )
    if source_root:
        prompt += (
            f" This run is sandboxed: the project source root `{source_root}` is mounted at `/workspace`; "
            "the terminal starts at `/workspace`. This run's writable artifacts are mounted at `/run-artifacts` "
            f"and at `{input_path.parent}`. Keep code edits inside `/workspace`; use ONLY paths inside "
            "`/workspace` and `/run-artifacts` for file/terminal tools — never host paths outside these mounts "
            "(e.g. `/home/filip/...` is not accessible inside the sandbox; use the `/workspace` mirror instead). "
            "The input file already contains the context you need: do not re-read host-path contracts. "
            "Read the input file EXACTLY ONCE (it is large; repeated reads waste tokens and time). "
            "Then answer the user prompt directly — for a greeting or a trivial question, reply in one or two sentences and stop. "
            "Do not run terminal probes (date/whoami/pwd/df) unless the prompt actually asks for system info. "
            "Do not re-read files you already read in this run."
        )
    else:
        prompt += (
            " Your working directory is this run's artifact directory; "
            "project files live under the workspace root (see input.md)."
        )
    return prompt


def _execute_runtime_process(
    run: dict,
    command: Sequence[str],
    timeout_seconds: int,
    *,
    workspace_root: str | Path | None = None,
    source_root: str = "",
    allowed_source_roots: Sequence[Path] = (),
) -> dict[str, object]:
    run_id = run["id"]
    artifact_path = Path(run["artifact_path"])
    if source_root:
        if workspace_root is None:
            return {"exit_code": 1, "stdout": "", "stderr": "Missing managed workspace root for sandboxed run", "timed_out": False}
        try:
            source_root_path = _validate_source_root(source_root, allowed_source_roots)
            artifact_path = _validate_run_artifact_root(artifact_path, workspace_root)
        except HTTPException as exc:
            return {"exit_code": 1, "stdout": "", "stderr": str(exc.detail), "timed_out": False}
    else:
        source_root_path = None
    runtime_events_path = artifact_path / "runtime-events.jsonl"
    prompt = run.get("prompt") or ""
    input_path = artifact_path / "input.md"
    runtime_prompt = _runtime_launcher_prompt(input_path, str(source_root_path) if source_root_path else "")
    env = os.environ.copy()
    env.update(
        {
            "HELM_RUN_ID": str(run_id),
            "HELM_RUN_MODE": run.get("mode") or "work",
            "HELM_RUN_PROMPT": prompt,
            "HELM_ARTIFACT_PATH": str(artifact_path),
            "HELM_INPUT_PATH": str(input_path),
            "HELM_RUN_CONTRACT_PATH": str(artifact_path / "run-contract.md"),
            "HELM_RUNTIME_EVENTS_JSONL": str(runtime_events_path),
        }
    )
    sandbox_profile = ""
    sandbox_config_original: str | None = None
    if source_root_path is not None:
        sandbox_env = _source_root_sandbox_environment(run, source_root_path, artifact_path)
        env.update(sandbox_env)
        # Hermes CLI bridges profile config.yaml terminal.* over env at startup,
        # replacing TERMINAL_DOCKER_VOLUMES/TERMINAL_DOCKER_ENV. Write the
        # per-run values into the sandbox profile config for the duration of
        # the run and restore afterwards (see _set_profile_terminal_config_values).
        try:
            profile_name = str(command[command.index("--profile") + 1]) if "--profile" in command else ""
        except (ValueError, IndexError):
            profile_name = ""
        if profile_name:
            try:
                sandbox_config_original = _set_profile_terminal_config_values(
                    profile_name,
                    {
                        "backend": "docker",
                        "docker_image": sandbox_env.get("TERMINAL_DOCKER_IMAGE", DEFAULT_SOURCE_ROOT_IMAGE),
                        "docker_network": "false",
                        "docker_mount_cwd_to_workspace": "false",
                        "docker_persist_across_processes": "false",
                        "docker_run_as_host_user": "true",
                        "docker_forward_env": "[]",
                        "docker_extra_args": "[]",
                        "docker_shared_container_key": '""',
                        "docker_volumes": sandbox_env.get("TERMINAL_DOCKER_VOLUMES", "[]"),
                        "docker_env": sandbox_env.get("TERMINAL_DOCKER_ENV", "{}"),
                        "cwd": sandbox_env.get("TERMINAL_CWD", "/workspace"),
                        "container_persistent": "false",
                        "container_cpu": sandbox_env.get("TERMINAL_CONTAINER_CPU", "1"),
                        "container_memory": sandbox_env.get("TERMINAL_CONTAINER_MEMORY", "1024"),
                    },
                )
                sandbox_profile = profile_name
            except (OSError, HTTPException):
                sandbox_config_original = None
    stdout_log = artifact_path / "runtime-stdout.log"
    chunks: list[str] = []
    stderr_chunks: list[str] = []
    try:
        proc = subprocess.Popen(
            [*command, runtime_prompt],
            cwd=str(artifact_path),
            env=env,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            bufsize=1,
            # Own session/process group: killing the runtime's group at stop
            # must never reach the uvicorn service (it inherited the server's
            # group before and stop killed Helm itself — page freeze 20:19).
            start_new_session=True,
        )
    except OSError as exc:
        return {"exit_code": None, "stdout": "", "stderr": str(exc), "timed_out": False, "cancelled": False}
    _register_active_process(run_id, proc)

    def _drain_stderr() -> None:
        # Must run concurrently: stderr is a pipe with a ~64KB kernel buffer.
        # Reading it only after the stdout loop deadlocks a child that is
        # verbose on stderr (AI runtimes routinely are).
        if proc.stderr is None:
            return
        try:
            for line in proc.stderr:
                stderr_chunks.append(line)
        except (OSError, ValueError):
            pass

    stderr_thread = threading.Thread(target=_drain_stderr, daemon=True)
    stderr_thread.start()

    timeout_flag: list[bool] = [False]

    def _on_deadline() -> None:
        # The stdout iterator blocks until the next line arrives, so an
        # in-loop deadline check cannot catch a child that stalls after
        # printing. A watchdog kill closes the pipes and unblocks the loop.
        if proc.poll() is None:
            timeout_flag[0] = True
            try:
                proc.kill()
            except OSError:
                pass

    watchdog = threading.Timer(max(1.0, float(timeout_seconds or 1)), _on_deadline)
    watchdog.daemon = True
    watchdog.start()
    stderr_log = artifact_path / "runtime-stderr.log"
    try:
        # Tee stdout + stderr to disk line-by-line so /api/runs/{id}/live and
        # /api/runs/{id}/terminal can stream them while the run is still executing.
        with stdout_log.open("w", encoding="utf-8") as log_handle:
            if proc.stdout is not None:
                for line in proc.stdout:
                    chunks.append(line)
                    log_handle.write(line)
                    log_handle.flush()
        # Write the concurrently-drained stderr to its own log for the terminal.
        if stderr_chunks:
            with stderr_log.open("w", encoding="utf-8") as err_handle:
                err_handle.write("".join(stderr_chunks))
        proc.wait()
    except OSError as exc:
        stderr_chunks.append(str(exc))
    finally:
        _unregister_active_process(run_id)
        watchdog.cancel()
        if sandbox_config_original is not None:
            try:
                _restore_profile_config(sandbox_profile, sandbox_config_original)
            except OSError:
                pass
        if proc.poll() is None:
            proc.kill()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                pass
        stderr_thread.join(timeout=5)
        for stream in (proc.stdout, proc.stderr):
            if stream is not None:
                try:
                    stream.close()
                except OSError:
                    pass

    timed_out = timeout_flag[0]
    with _active_processes_lock:
        cancel_was_requested = int(run_id) in _cancel_requested
        _cancel_requested.discard(int(run_id))
    cancelled = bool(
        cancel_was_requested
        and proc.returncode not in (0, None)
        and not timed_out
    )
    return {
        "exit_code": None if timed_out else proc.returncode,
        "stdout": "".join(chunks),
        "stderr": "".join(stderr_chunks),
        "timed_out": timed_out,
        "cancelled": cancelled,
    }


def _extract_test_results(text: str) -> str:
    """Pull a pytest/jest-style result line out of runtime stdout. Deterministic, no LLM."""
    if not text:
        return ""
    for pattern in TEST_RESULT_PATTERNS:
        match = pattern.search(text)
        if match:
            return match.group(0).strip()[:300]
    return ""


def _summarise_runtime_stdout(text: str, limit: int = 600) -> str:
    """Prefer the agent's own closing lines; they read as a human summary."""
    lines = [line.rstrip() for line in (text or "").splitlines() if line.strip()]
    if not lines:
        return ""
    tail = lines[-12:]
    summary = "\n".join(tail).strip()
    if len(summary) > limit:
        summary = summary[: limit - 1].rstrip() + "…"
    return summary


def _auto_run_summary(conn, run: dict, result: dict[str, object]) -> None:
    """Generate a run summary from artifacts already on disk.

    Deliberately LLM-free: everything here is harvested from data the run
    already produced (stdout, diff, tool activity). Never overwrites a summary
    that already exists, so a human-authored summary always wins and repeated
    finalisation stays idempotent.
    """
    run_id = run["id"]
    try:
        if get_run_summary(conn, run_id) is not None:
            return
        chat = conn.execute("SELECT project_id FROM chats WHERE id = ?", (run["chat_id"],)).fetchone()
        if chat is None:
            return

        # Scrub BEFORE summarising: summaries are persisted and re-injected into
        # later prompts, so an unredacted secret would propagate across runs.
        stdout = _scrub_secrets(str(result.get("stdout") or ""))

        tool_count = conn.execute(
            "SELECT COUNT(*) FROM run_events WHERE run_id = ? AND type = 'tool_activity'",
            (run_id,),
        ).fetchone()[0]

        # M20 guard: require evidence the runtime actually produced something.
        # A run that never dispatched has no stdout and no tool activity; its
        # artifacts are still untouched templates ("_TODO: vystup stage._").
        # Summarising those persists a fabricated result which then gets
        # re-injected into later prompts as project context.
        if not stdout.strip() and not tool_count:
            return

        summary_text = _summarise_runtime_stdout(stdout) or _scrub_secrets(
            (run.get("prompt") or "").strip()[:600]
        )
        tests = _extract_test_results(stdout)

        changes = ""
        # Scope to what THIS run changed, using the baseline captured at run
        # creation. None means no baseline (legacy run) -> report no file list
        # rather than falling back to a repo-wide `git diff HEAD`, which would
        # attribute unrelated working-tree edits to this run.
        changed_files = _run_scoped_changed_files(run.get("base_commit"), repo=_run_source_root(conn, run))
        if changed_files:
            names = changed_files[:8]
            changes = f"{len(changed_files)} file(s): " + ", ".join(names)
            if len(changed_files) > 8:
                changes += f", +{len(changed_files) - 8} more"

        tool_count = conn.execute(
            "SELECT COUNT(*) FROM run_events WHERE run_id = ? AND type = 'tool_activity'",
            (run_id,),
        ).fetchone()[0]
        if tool_count:
            changes = (changes + " | " if changes else "") + f"{tool_count} tool call(s)"

        next_actions = ""
        hint = _SUMMARY_NEXT_HINTS.search(stdout)
        if hint:
            next_actions = _scrub_secrets(hint.group(1).strip())[:300]

        create_or_update_run_summary(
            conn,
            run_id=run_id,
            project_id=chat["project_id"],
            summary=summary_text,
            changes=changes,
            tests=tests,
            next_actions=next_actions,
        )
        _record_run_event(
            conn,
            run_id,
            "run_summary_generated",
            {"auto": True, "has_tests": bool(tests), "has_changes": bool(changes)},
            str(run.get("artifact_path") or ""),
        )
    except Exception as exc:  # pragma: no cover - summary must never fail a run
        logger.warning("auto run summary failed for run %s: %s", run_id, exc)


def _failure_details(blob: str, run: dict | None = None, source_root: Path | None = None) -> dict:
    """Evidence behind a failing-tests gate: which tests failed and whether the
    failures plausibly belong to this run's diff.

    Deterministic (regex + git), never LLM: `failing_tests` from pytest's short
    summary, `changed_files` from the run-scoped git diff (M20), and
    `failures_look_preexisting` = no failing test maps to a file this run
    touched, i.e. the same failures would appear on a clean HEAD too.
    """
    failing_tests: list[str] = _FAILED_LINE_RE.findall(blob)[:10]
    details: dict[str, object] = {"failing_tests": failing_tests}
    changed: list[str] | None = None
    if run is not None:
        try:
            changed = _run_scoped_changed_files(run.get("base_commit"), repo=source_root)
        except OSError:
            changed = None
    if changed:
        details["changed_files"] = changed[:12]
        failing = [t.split("::")[0] for t in failing_tests]
        # Conservative: a failing test whose FILE this run edited = caused by
        # the run; otherwise (unknown linkage) assume caused-by-run and keep
        # the run in review for a human.
        details["failures_look_preexisting"] = bool(failing) and not any(
            name and any(name in c for c in changed) for name in failing
        )
    return details


def _assess_run_completion(
    result: dict[str, object],
    run: dict | None = None,
    source_root: Path | None = None,
) -> dict[str, object]:
    """Decide whether a finished run is safe to auto-complete.

    Returns {"auto_complete": bool, "needs_attention": bool, "reason": str,
    "details": dict}. Conservative by design: anything ambiguous stays in
    review for a human.
    """
    stdout = str(result.get("stdout") or "")
    stderr = str(result.get("stderr") or "")
    blob = f"{stdout}\n{stderr}"

    failures = _TEST_FAILURE_RE.search(blob)
    if failures and failures.group(1) != "0":
        details = _failure_details(blob, run, source_root)
        reason = f"{failures.group(1)} failing test(s)"
        if details.get("failures_look_preexisting") is True:
            reason += " — failing files this run never touched (likely pre-existing)"
        else:
            reason += " — needs your review"
        return {
            "auto_complete": False,
            "needs_attention": True,
            "reason": reason,
            "details": details,
        }
    if _ERROR_MARKERS.search(blob):
        return {
            "auto_complete": False,
            "needs_attention": True,
            "reason": "error/traceback in runtime output",
            "details": {},
        }
    if _EXTERNAL_ACTION_RE.search(blob):
        return {
            "auto_complete": False,
            "needs_attention": True,
            "reason": "external action detected — approval required",
            "details": {},
        }
    return {
        "auto_complete": True,
        "needs_attention": False,
        "reason": "clean run, no failures detected",
        "details": {},
    }


def _finalize_runtime_bridge(conn, run: dict, result: dict[str, object]) -> None:
    run_id = run["id"]
    artifact_path = Path(run["artifact_path"])
    runtime_events_path = artifact_path / "runtime-events.jsonl"
    _write_runtime_output(artifact_path, run, result)
    _ingest_runtime_events(conn, run_id, runtime_events_path, str(artifact_path))
    if result["exit_code"] == 0 and not result["timed_out"]:
        conn.execute(
            "UPDATE runs SET status = ?, current_stage = ?, stage_status = ?, error = NULL, waiting_for_tokens = 0 WHERE id = ?",
            ("review", "review", "active", run_id),
        )
        assistant_message = _plain_assistant_message(result)
        if assistant_message:
            conn.execute(
                "INSERT INTO messages(chat_id, role, content) VALUES (?, ?, ?)",
                (run["chat_id"], "assistant", assistant_message),
            )
        _record_run_event(
            conn,
            run_id,
            "runtime_completed",
            {
                "exit_code": 0,
                "stdout_size": len(str(result["stdout"])),
                "stderr_size": len(str(result["stderr"])),
                "assistant_message_saved": bool(assistant_message),
            },
            str(artifact_path),
        )
        _record_run_event(conn, run_id, "stage_started", {"stage": "review", "label": STAGE_LABELS["review"]}, str(artifact_path))
        _harvest_runtime_tool_events(conn, run_id, str(artifact_path))
        syntax_results = _python_syntax_check(artifact_path)
        syntax_failed = sum(1 for r in syntax_results if not r["ok"])
        if syntax_results:
            _record_run_event(
                conn,
                run_id,
                "syntax_check",
                {"files": syntax_results, "checked": len(syntax_results),
                 "failed": syntax_failed},
                str(artifact_path),
            )
        _auto_run_summary(conn, run, result)
        # M18: a clean run must finish on its own. Previously every run parked
        # in `review` waiting for a manual approve that never came (live DB had
        # 16/18 stuck there, 0 ever reaching final_output).
        assessment = _assess_run_completion(
            result, run=run, source_root=_run_source_root(conn, run)
        )
        if assessment["auto_complete"]:
            conn.execute(
                "UPDATE runs SET status = ?, current_stage = ?, stage_status = ?, needs_attention = 0, attention_reason = '', attention_details = '' WHERE id = ?",
                ("completed", "final_output", "done", run_id),
            )
            _record_run_event(
                conn,
                run_id,
                "run_auto_completed",
                {"reason": assessment["reason"], "from_stage": "review"},
                str(artifact_path),
            )
            _record_run_event(
                conn,
                run_id,
                "stage_started",
                {"stage": "final_output", "label": STAGE_LABELS["final_output"]},
                str(artifact_path),
            )
            sse_broadcaster.broadcast_sync("run_completed", {
                "run_id": run_id, "status": "completed", "reason": assessment["reason"],
            })
        else:
            conn.execute(
                "UPDATE runs SET needs_attention = 1, attention_reason = ?, attention_details = ? WHERE id = ?",
                (
                    str(assessment["reason"]),
                    json.dumps(assessment.get("details") or {}, ensure_ascii=False),
                    run_id,
                ),
            )
            _record_run_event(
                conn,
                run_id,
                "run_needs_attention",
                {"reason": assessment["reason"], "details": assessment.get("details") or {}},
                str(artifact_path),
            )
            sse_broadcaster.broadcast_sync("run_needs_attention", {
                "run_id": run_id, "reason": assessment["reason"],
                "details": assessment.get("details") or {},
            })
    elif result.get("cancelled"):
        conn.execute(
            "UPDATE runs SET status = ?, current_stage = ?, stage_status = ?, error = NULL, waiting_for_tokens = 0 WHERE id = ?",
            ("cancelled", "execute", "done", run_id),
        )
        _record_run_event(
            conn,
            run_id,
            "runtime_cancelled",
            {"exit_code": result.get("exit_code"), "timed_out": result["timed_out"]},
            str(artifact_path),
        )
        sse_broadcaster.broadcast_sync("run_cancelled", {
            "run_id": run_id, "status": "cancelled",
        })
    elif _is_token_exhaustion_error(result):
        refresh_seconds = _get_token_refresh_seconds(60)
        refresh_at = _seconds_from_now_iso(refresh_seconds)
        conn.execute(
            "UPDATE runs SET status = ?, waiting_for_tokens = 1, token_refresh_seconds = ?, token_refresh_at = ?, error = NULL WHERE id = ?",
            ("waiting_for_tokens", refresh_seconds, refresh_at, run_id),
        )
        _record_run_event(
            conn,
            run_id,
            "runtime_waiting_for_tokens",
            {
                "exit_code": result.get("exit_code"),
                "timed_out": result.get("timed_out"),
                "refresh_seconds": refresh_seconds,
                "refresh_at": refresh_at,
                "pattern_matched": _matched_token_pattern(result),
            },
            str(artifact_path),
        )
        sse_broadcaster.broadcast_sync("run_waiting_for_tokens", {
            "run_id": run_id, "refresh_seconds": refresh_seconds, "refresh_at": refresh_at,
        })
    else:
        exit_code = result["exit_code"]
        error = "Runtime bridge timed out" if result["timed_out"] else f"Runtime bridge failed with exit code {exit_code}"
        conn.execute(
            "UPDATE runs SET status = ?, current_stage = ?, stage_status = ?, error = ?, waiting_for_tokens = 0 WHERE id = ?",
            ("failed", "execute", "failed", error, run_id),
        )
        _record_run_event(
            conn,
            run_id,
            "runtime_failed",
            {"exit_code": exit_code, "timed_out": result["timed_out"], "stderr_size": len(str(result["stderr"]))},
            str(artifact_path),
        )
        sse_broadcaster.broadcast_sync("run_failed", {
            "run_id": run_id, "error": error, "exit_code": exit_code, "timed_out": result["timed_out"],
        })


def _plain_assistant_message(result: dict[str, object]) -> str:
    stdout = str(result.get("stdout") or "").strip()
    if not stdout:
        return ""
    return stdout


def _ingest_runtime_events(conn, run_id: int, events_path: Path, artifact_path: str) -> None:
    if not events_path.exists() or not events_path.is_file():
        return
    offset_path = Path(artifact_path) / ".runtime-events.offset"
    try:
        offset = int(offset_path.read_text(encoding="utf-8").strip() or "0") if offset_path.exists() else 0
    except (OSError, ValueError):
        offset = 0
    try:
        with events_path.open("r", encoding="utf-8") as handle:
            handle.seek(offset)
            lines = []
            for _, line in zip(range(200), handle):
                lines.append(line[:10_000])
            new_offset = handle.tell()
    except OSError:
        return
    for line in lines:
        if not line.strip():
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        event_type = str(event.get("type") or "")
        payload = event.get("payload") if isinstance(event.get("payload"), dict) else {}
        if event_type not in RUNTIME_EVENT_TYPES:
            continue
        _record_run_event(conn, run_id, event_type, payload, artifact_path)
    try:
        offset_path.write_text(str(new_offset), encoding="utf-8")
    except OSError:
        pass


def _harvest_runtime_tool_events(conn, run_id: int, artifact_path: str) -> None:
    """Import tool calls recorded by the runtime agent for this run's artifact dir.

    Sessions are matched by the artifact path appearing in their system prompt
    (the runtime runs with cwd set to the artifact dir). Import is idempotent:
    already-recorded (run_id, external message id) pairs are skipped. A process
    lock serialises the read-then-insert so concurrent polling of
    /api/runs/{id}/events and /api/runs/{id}/live cannot double-insert.
    """
    if not artifact_path:
        return
    state_db = _runtime_state_db_path()
    if state_db is None:
        return

    with _TOOL_HARVEST_LOCK:
        already: set[int] = set()
        for row in conn.execute(
            "SELECT payload_json FROM run_events WHERE run_id = ? AND type = 'tool_activity'",
            (run_id,),
        ):
            try:
                payload = json.loads(row[0] or "{}")
            except (json.JSONDecodeError, TypeError):
                continue
            external_id = payload.get("external_message_id")
            if isinstance(external_id, int):
                already.add(external_id)

        try:
            source = sqlite3.connect(f"file:{state_db}?mode=ro", uri=True)
            source.row_factory = sqlite3.Row
        except sqlite3.Error:
            return

        try:
            session_ids: list[str] = []
            try:
                cols = {row[1] for row in source.execute("PRAGMA table_info(sessions)")}
                if "cwd" in cols:
                    session_rows = source.execute(
                        "SELECT id FROM sessions WHERE cwd = ?",
                        (artifact_path,),
                    ).fetchall()
                    session_ids = [row[0] for row in session_rows]
                if not session_ids:
                    session_ids = [
                        row[0]
                        for row in source.execute(
                            "SELECT id FROM sessions WHERE system_prompt LIKE ?",
                            (f"%{artifact_path}%",),
                        ).fetchall()
                    ]
            except sqlite3.Error:
                return
            if not session_ids:
                return
            placeholders = ",".join("?" for _ in session_ids)
            # Two distinct shapes carry tool information and BOTH matter:
            #   * assistant rows with a tool_calls JSON array (planned calls)
            #   * role='tool' rows where tool_calls is NULL and the executed
            #     tool name sits in tool_name (this is the common case)
            # Filtering on tool_calls alone dropped ~96% of real tool activity.
            rows = source.execute(
                f"SELECT id, tool_calls, tool_name, role FROM messages WHERE session_id IN ({placeholders}) "
                "AND ((tool_calls IS NOT NULL AND tool_calls != '') "
                "     OR (tool_name IS NOT NULL AND tool_name != '')) "
                "ORDER BY id LIMIT ?",
                (*session_ids, TOOL_HARVEST_MAX_ROWS),
            ).fetchall()
        except sqlite3.Error:
            return
        finally:
            source.close()

        for row in rows:
            external_id = row["id"]
            if external_id in already:
                continue

            keys = row.keys()
            raw_tool_calls = row["tool_calls"] if "tool_calls" in keys else None
            executed_name = str((row["tool_name"] if "tool_name" in keys else "") or "").strip()

            # role='tool' row: the tool already ran, name is in tool_name.
            if executed_name and not raw_tool_calls:
                _record_run_event(
                    conn,
                    run_id,
                    "tool_activity",
                    {
                        "tool": executed_name,
                        "summary": _tool_call_summary(executed_name, None),
                        "source": "runtime_state_db",
                        "external_message_id": external_id,
                    },
                    artifact_path,
                )
                already.add(external_id)
                continue

            try:
                calls = json.loads(raw_tool_calls or "[]")
            except (json.JSONDecodeError, TypeError):
                continue
            if not isinstance(calls, list):
                continue
            for call in calls:
                if not isinstance(call, dict):
                    continue
                raw_function = call.get("function")
                function: dict = raw_function if isinstance(raw_function, dict) else {}
                name = str(function.get("name") or call.get("name") or "").strip()
                if not name:
                    continue
                _record_run_event(
                    conn,
                    run_id,
                    "tool_activity",
                    {
                        "tool": name,
                        "summary": _tool_call_summary(name, function.get("arguments")),
                        "source": "runtime_state_db",
                        "external_message_id": external_id,
                    },
                    artifact_path,
                )
            already.add(external_id)
        conn.commit()


def _python_syntax_check(artifact_path: str | Path) -> list[dict[str, object]]:
    """A-tier: compile-check *.py files under the run artifact dir without
    executing them. Bounded: max 20 files, each read capped at 256 kB.
    Never raises; unreadable files are skipped."""
    root = Path(artifact_path)
    results: list[dict[str, object]] = []
    try:
        candidates = sorted(root.rglob("*.py"))[:20]
    except OSError:
        return results
    for path in candidates:
        try:
            source = path.read_bytes()[:262_144]
        except OSError:
            continue
        try:
            compile(source, str(path), "exec", dont_inherit=True)
            results.append({"path": str(path), "ok": True})
        except SyntaxError as exc:
            results.append({"path": str(path), "ok": False, "error": f"{exc.msg} (line {exc.lineno})"})
    return results


def _write_runtime_output(artifact_path: Path, run: dict, result: dict[str, object]) -> None:
    stdout = str(result.get("stdout") or "").strip()
    stderr = str(result.get("stderr") or "").strip()
    sections = [
        "# Runtime output",
        "",
        f"Run: #{run['id']}",
        f"Mode: {run.get('mode') or 'work'}",
        "",
        "## Prompt",
        "",
        run.get("prompt") or "",
        "",
        "## stdout",
        "",
        stdout or "_No stdout._",
    ]
    if stderr:
        sections.extend(["", "## stderr", "", stderr])
    sections.extend(["", f"Exit code: {result.get('exit_code')}", f"Timed out: {result.get('timed_out')}", ""])
    (artifact_path / "output.md").write_text("\n".join(sections), encoding="utf-8")
