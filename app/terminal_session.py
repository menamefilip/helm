"""Interactive terminal sessions for source-root projects (roadmap P1.8).

Runs a shell inside the existing source sandbox image (network off, host
user, source root rw at /workspace) and bridges it over WebSocket. Fail-closed:
a project gets a session only with an allow-listed, verified source root —
same rule as starting a source-root runtime.

Design notes:
- One long-lived container per session, named `helm-terminal-<session>` so a
  leaked session can be force-removed.
- Output goes through a bounded ring buffer; late joiners replay it.
- The command is injectable so tests run a plain `bash` instead of Docker.
"""
from __future__ import annotations

import os
import pty
import subprocess
import threading
import time
import tty
import uuid
from collections import deque
from collections.abc import Callable
from pathlib import Path

from .source_sandbox import DEFAULT_SOURCE_ROOT_IMAGE, SOURCE_ROOT_CONTAINER_PATH

BUFFER_BYTES = 262_144
IDLE_TIMEOUT_SECONDS = 900
HARD_MAX_SECONDS = 3_600


class TerminalSession:
    def __init__(
        self,
        session_id: str,
        project_id: int,
        source_root: Path,
        proc: subprocess.Popen,
        on_exit: Callable[[str], None],
    ) -> None:
        self.id = session_id
        self.project_id = project_id
        self.source_root = source_root
        self.proc = proc
        # `proc` was started with a host pty: its stdout/stderr ARE the pty
        # slave. The parent keeps the master fd for read/write. Kept here so
        # stop() can close it.
        self._master_fd: int | None = getattr(proc, "_helm_master_fd", None)
        self.created_at = time.monotonic()
        self.last_activity = time.monotonic()
        self.buffer: deque[bytes] = deque()
        self.buffered_bytes = 0
        self.cursor = 0  # total bytes ever appended
        self._listeners: list[Callable[[bytes], None]] = []
        self._lock = threading.Lock()
        self._on_exit = on_exit
        self._alive = True
        self._reader = threading.Thread(target=self._read_loop, daemon=True)
        self._reader.start()

    @property
    def alive(self) -> bool:
        return self._alive and self.proc.poll() is None

    def _read_loop(self) -> None:
        fd = self._master_fd
        if fd is None:
            self._alive = False
            self._on_exit(self.id)
            return
        try:
            # os.read on a pty master returns as soon as any output arrives
            # (unlike BufferedReader.read(n), which waits for n bytes).
            while True:
                try:
                    chunk = os.read(fd, 4096)
                except OSError:
                    break  # pty closed: container/shell exited
                if not chunk:
                    break
                self.append(chunk)
        finally:
            self._alive = False
            self._on_exit(self.id)

    def append(self, data: bytes) -> None:
        with self._lock:
            self.buffer.append(data)
            self.buffered_bytes += len(data)
            self.cursor += len(data)
            while self.buffered_bytes > BUFFER_BYTES:
                dropped = self.buffer.popleft()
                self.buffered_bytes -= len(dropped)
            listeners = list(self._listeners)
        self.last_activity = time.monotonic()
        for listener in listeners:
            try:
                listener(data)
            except Exception:
                # A dead WebSocket must not kill the shell session.
                pass

    def snapshot(self, since_cursor: int = 0) -> tuple[bytes, int]:
        """Bytes appended since `since_cursor`, plus the new cursor."""
        with self._lock:
            if since_cursor >= self.cursor - self.buffered_bytes:
                # Still inside the ring: replay only what remains buffered.
                keep = max(0, self.cursor - since_cursor)
                kept: list[bytes] = []
                remaining = keep
                for chunk in reversed(self.buffer):
                    if remaining <= 0:
                        break
                    kept.append(chunk)
                    remaining -= len(chunk)
                data = b"".join(reversed(kept))
                return data, self.cursor
            # Requested offset already evicted: caller falls back to full replay.
            return b"".join(self.buffer), self.cursor

    def write(self, data: str) -> bool:
        if not self.alive or self._master_fd is None:
            return False
        try:
            os.write(self._master_fd, data.encode("utf-8", errors="replace"))
        except OSError:
            return False
        self.last_activity = time.monotonic()
        return True

    def subscribe(self, listener: Callable[[bytes], None]) -> None:
        with self._lock:
            self._listeners.append(listener)

    def unsubscribe(self, listener: Callable[[bytes], None]) -> None:
        with self._lock:
            if listener in self._listeners:
                self._listeners.remove(listener)

    def stop(self) -> None:
        self._alive = False
        if self._master_fd is not None:
            try:
                os.close(self._master_fd)
            except OSError:
                pass
            self._master_fd = None
        try:
            self.proc.terminate()
            self.proc.wait(timeout=5)
        except (OSError, subprocess.TimeoutExpired):
            try:
                self.proc.kill()
            except OSError:
                pass


class TerminalSessionManager:
    def __init__(self, command_builder=None) -> None:
        self._sessions: dict[str, TerminalSession] = {}
        self._lock = threading.Lock()
        # Injected in tests; default builds a `docker run` shell.
        self._command_builder = command_builder or self._docker_command

    @staticmethod
    def _docker_command(source_root: Path, image: str, session_id: str) -> list[str]:
        return [
            "docker",
            "run",
            "--rm",
            "-i",
            "-t",
            "--name",
            f"helm-terminal-{session_id}",
            "--network",
            "none",
            "--init",
            "-v",
            f"{source_root}:{SOURCE_ROOT_CONTAINER_PATH}:rw",
            "-w",
            SOURCE_ROOT_CONTAINER_PATH,
            "--user",
            f"{os.getuid()}:{os.getgid()}",
            "-e",
            "TERM=xterm-256color",
            image,
            "bash",
            "--norc",
        ]

    def start(self, project_id: int, source_root: Path, image: str = DEFAULT_SOURCE_ROOT_IMAGE) -> TerminalSession:
        session_id = uuid.uuid4().hex[:12]
        command = self._command_builder(source_root, image, session_id)
        # A real pty is required: `docker run -t` refuses a non-TTY stdin
        # ("the input device is not a TTY"), and a pty gives the shell proper
        # echo/line discipline inside the container. Raw mode on the master
        # keeps the host side a dumb byte pipe (container pty does the echo).
        master_fd, slave_fd = pty.openpty()
        try:
            tty.setraw(master_fd)
            proc = subprocess.Popen(
                command,
                stdin=slave_fd,
                stdout=slave_fd,
                stderr=slave_fd,
                cwd=str(source_root),
                close_fds=True,
            )
        except BaseException:
            os.close(master_fd)
            os.close(slave_fd)
            raise
        finally:
            # Parent must drop its slave copy, otherwise the master never
            # sees EOF when the child exits.
            try:
                os.close(slave_fd)
            except OSError:
                pass
        # Communicate the master fd through the proc object: the injected
        # command_builder contract only produces argv.
        proc._helm_master_fd = master_fd  # type: ignore[attr-defined]
        session = TerminalSession(session_id, project_id, source_root, proc, self._on_exit)
        with self._lock:
            self._sessions[session_id] = session
        return session

    def _on_exit(self, session_id: str) -> None:
        # Keep the entry briefly so late output readers still resolve; GC drops it.
        pass

    def get(self, session_id: str) -> TerminalSession | None:
        with self._lock:
            session = self._sessions.get(session_id)
        if session is None:
            return None
        age = time.monotonic() - session.created_at
        idle = time.monotonic() - session.last_activity
        if age > HARD_MAX_SECONDS or idle > IDLE_TIMEOUT_SECONDS or not session.alive:
            self.stop(session_id)
            return None
        return session

    def stop(self, session_id: str) -> bool:
        with self._lock:
            session = self._sessions.pop(session_id, None)
        if session is None:
            return False
        session.stop()
        # Best-effort container cleanup for the named Docker session.
        # Must never raise: tests build sessions from a plain `bash` builder
        # and the sandbox image has no docker CLI — the FileNotFoundError used
        # to crash stop() and fail two tests inside the runtime sandbox.
        try:
            subprocess.run(
                ["docker", "rm", "-f", f"helm-terminal-{session_id}"],
                capture_output=True,
                timeout=15,
                check=False,
            )
        except (OSError, subprocess.SubprocessError):
            pass
        return True

    def stop_for_project(self, project_id: int) -> int:
        with self._lock:
            ids = [sid for sid, s in self._sessions.items() if s.project_id == project_id]
        for sid in ids:
            self.stop(sid)
        return len(ids)

    def sweep(self) -> int:
        """Drop sessions past the hard cap. Cheap, called from the API."""
        with self._lock:
            ids = list(self._sessions)
        removed = 0
        for sid in ids:
            if self.get(sid) is None and sid:
                removed += 1
        return removed


MANAGER = TerminalSessionManager()
