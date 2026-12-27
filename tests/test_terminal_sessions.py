"""Terminal sessions (roadmap P1.8): fail-closed gate + real shell I/O.

The shell command is injected as a plain `bash` so tests exercise the real
session machinery (pty-less pipe, ring buffer, snapshot, stop) without Docker.
"""
import time

from app.terminal_session import TerminalSessionManager
from tests.conftest import make_client


def _project_with_source_root(client, tmp_path, ready=True, monkeypatch=None):
    """Project whose source_root is allow-listed; sandbox readiness injected."""
    root = tmp_path / "src"
    root.mkdir()
    state = client.get("/api/state").json()
    project = state["projects"][0]
    # allow-list only this scratch root for the test app
    client.app.state.allowed_source_roots = (root,)
    resp = client.put(
        f"/api/projects/{project['id']}/source-root", json={"source_root": str(root)}
    )
    assert resp.status_code == 200, resp.text
    client.app.state.source_root_sandbox_ready = ready
    client.app.state.source_root_sandbox_profile = "unused-in-test"
    client.app.state.source_root_sandbox_image = "unused-in-test"
    return project, root


def test_terminal_is_blocked_without_source_root(tmp_path):
    client, _ = make_client(tmp_path)
    state = client.get("/api/state").json()
    project = state["projects"][0]
    resp = client.post(f"/api/projects/{project['id']}/terminal/sessions")
    assert resp.status_code == 409
    assert "no source root" in resp.json()["detail"]


def test_terminal_is_blocked_until_sandbox_verified(tmp_path):
    client, _ = make_client(tmp_path)
    project, _root = _project_with_source_root(client, tmp_path, ready=False)
    resp = client.post(f"/api/projects/{project['id']}/terminal/sessions")
    assert resp.status_code == 409
    assert "sandbox is verified" in resp.json()["detail"]


def test_session_runs_commands_and_snapshots_output(tmp_path, monkeypatch):
    client, _ = make_client(tmp_path)
    project, root = _project_with_source_root(client, tmp_path, ready=True)

    # Real shell, no Docker: `bash` reading stdin from a pipe.
    from app import terminal_session as ts

    monkeypatch.setattr(
        ts.MANAGER,
        "_command_builder",
        lambda source_root, image, sid: ["bash", "--norc", "-i"],
    )
    resp = client.post(f"/api/projects/{project['id']}/terminal/sessions")
    assert resp.status_code == 201, resp.text
    payload = resp.json()
    session = ts.MANAGER.get(payload["session_id"])
    assert session is not None
    assert payload["cwd"] == str(root)

    session.write("echo TERMINAL_BEACON_$$\n")
    deadline = time.time() + 5
    data = b""
    while time.time() < deadline:
        data, _cursor = session.snapshot(0)
        if b"TERMINAL_BEACON_" in data:
            break
        time.sleep(0.05)
    assert b"TERMINAL_BEACON_" in data, data

    # stop tears the session down
    assert client.post(f"/api/terminal/sessions/{payload['session_id']}/stop").json() == {"stopped": True}
    assert ts.MANAGER.get(payload["session_id"]) is None


def test_stop_unknown_session_is_404(tmp_path):
    client, _ = make_client(tmp_path)
    resp = client.post("/api/terminal/sessions/nope/stop")
    assert resp.status_code == 404


def test_manager_ring_buffer_drops_oldest_bytes():
    manager = TerminalSessionManager(
        command_builder=lambda *_: ["bash", "--norc", "-c", "cat"]
    )
    session = manager.start(1, __import__("pathlib").Path("/tmp"))
    try:
        from app import terminal_session as ts

        for i in range(100):
            session.append(b"x" * 8192)  # 800 KB > 256 KB cap
        assert session.buffered_bytes <= ts.BUFFER_BYTES
        assert session.cursor == 100 * 8192  # cursor keeps total history
    finally:
        manager.stop(session.id)
