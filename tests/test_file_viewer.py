"""File content viewer backend (M-P1 G1): source-root gated reads.

Fail-closed mirrors the tree endpoint: absolute paths, `..` and symlink
escapes are refused; binaries and non-UTF-8 payloads return 415.
"""
from pathlib import Path

from tests.conftest import make_client


def _project(client, tmp_path):
    root = tmp_path / "repo"
    (root / "pkg").mkdir(parents=True)
    state = client.get("/api/state").json()
    project = state["projects"][0]
    client.app.state.allowed_source_roots = (root,)
    resp = client.put(
        f"/api/projects/{project['id']}/source-root", json={"source_root": str(root)}
    )
    assert resp.status_code == 200, resp.text
    client.app.state.source_root_sandbox_ready = True
    client.app.state.source_root_sandbox_profile = "unused"
    client.app.state.source_root_sandbox_image = "unused"
    return project["id"], root


def test_reads_text_file_from_source_root(tmp_path):
    client, _ = make_client(tmp_path)
    pid, root = _project(client, tmp_path)
    (root / "pkg" / "mod.py").write_text("print('hi')\n", encoding="utf-8")
    resp = client.get(
        "/api/files/content", params={"project_id": pid, "path": "pkg/mod.py"}
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["content"] == "print('hi')\n"
    assert body["path"] == "pkg/mod.py"
    assert body["root"] == str(root)


def test_rejects_parent_traversal(tmp_path):
    client, _ = make_client(tmp_path)
    pid, root = _project(client, tmp_path)
    (tmp_path / "secret.txt").write_text("nope", encoding="utf-8")
    resp = client.get(
        "/api/files/content", params={"project_id": pid, "path": "../secret.txt"}
    )
    assert resp.status_code == 400


def test_rejects_absolute_path(tmp_path):
    client, _ = make_client(tmp_path)
    pid, root = _project(client, tmp_path)
    resp = client.get(
        "/api/files/content", params={"project_id": pid, "path": "/etc/passwd"}
    )
    assert resp.status_code == 400


def test_rejects_symlink_escape(tmp_path):
    client, _ = make_client(tmp_path)
    pid, root = _project(client, tmp_path)
    outside = tmp_path / "outside.txt"
    outside.write_text("secret", encoding="utf-8")
    (root / "link.txt").symlink_to(outside)
    resp = client.get(
        "/api/files/content", params={"project_id": pid, "path": "link.txt"}
    )
    assert resp.status_code == 400


def test_rejects_binary_and_missing(tmp_path):
    client, _ = make_client(tmp_path)
    pid, root = _project(client, tmp_path)
    (root / "blob.bin").write_bytes(b"\x00\x01\x02")
    resp = client.get(
        "/api/files/content", params={"project_id": pid, "path": "blob.bin"}
    )
    assert resp.status_code == 415
    resp = client.get(
        "/api/files/content", params={"project_id": pid, "path": "nope.txt"}
    )
    assert resp.status_code == 404


def test_rejects_file_over_one_mb(tmp_path):
    client, _ = make_client(tmp_path)
    pid, root = _project(client, tmp_path)
    (root / "big.txt").write_text("x" * 1_000_001, encoding="utf-8")
    resp = client.get(
        "/api/files/content", params={"project_id": pid, "path": "big.txt"}
    )
    assert resp.status_code == 413
