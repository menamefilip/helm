"""Regression: stopping a runtime run must never kill the Helm service itself.

Field bug 2026-12-28 20:18:59: Popen had no start_new_session, so the
runtime child inherited uvicorn's process group, and stop_run_process's
killpg(SIGTERM) hit the whole group — uvicorn got SIGTERM, shutdown hung
90s on open connections, systemd killed the cgroup and restarted: the
page froze and Filip had to reload.
"""
import os
import signal
import subprocess
import sys
import time


def test_runtime_popen_starts_its_own_session():
    src = open("app/runtime_bridge.py", encoding="utf-8").read()
    assert "start_new_session=True" in src
    # guard exists even if a child somehow shares our group
    assert "pgid == os.getpgid(os.getpid())" in src


def test_kill_process_group_refuses_own_group():
    """_kill_process_group on a child in OUR group must signal only the
    child — the calling process (pytest = stand-in for uvicorn) survives."""
    from app.runtime_bridge import _kill_process_group

    proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    try:
        # no start_new_session -> child shares pytest's group (like the bug)
        assert os.getpgid(proc.pid) == os.getpgid(os.getpid())
        assert _kill_process_group(proc, signal.SIGTERM) is True
        proc.wait(timeout=5)
        assert proc.poll() is not None
        # self check: we are obviously alive; the real assertion is that
        # _kill_process_group returned without raising/signal to us
        os.kill(os.getpid(), 0)
    finally:
        if proc.poll() is None:
            proc.kill()


def test_stop_signal_paths_never_broad_killpg():
    """Both stop paths (live handle + pidfile fallback) branch on own-group."""
    src = open("app/runtime_bridge.py", encoding="utf-8").read()
    # helper guard (live handle path)
    assert "pgid == os.getpgid(os.getpid())" in src
    # fallback guard (pidfile path) — kill only the pid, never our group
    assert "own_pgid = os.getpgid(os.getpid())" in src
    assert "if pgid == own_pgid:" in src
    assert "os.kill(pid, sig)" in src  # per-pid fallback branch exists
