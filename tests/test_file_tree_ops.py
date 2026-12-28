"""File-tree create/delete ops (M-P1): gated like the viewer, fail-closed."""
from pathlib import Path

from tests.conftest import make_client


def _setup(tmp_path):
    client, _ = make_client(tmp_path)
    root = tmp_path / "repo"
    (root / "sub").mkdir(parents=True)
    (root / "sub" / "inner.txt").write_text("keep", encoding="utf-8")
    (root / "file.txt").write_text("body", encoding="utf-8")
    state = client.get("/api/state").json()
    project = state["projects"][0]
    client.app.state.allowed_source_roots = (root,)
    resp = client.put(
        f"/api/projects/{project['id']}/source-root", json={"source_root": str(root)}
    )
    assert resp.status_code == 200, resp.text
    return client, root, project["id"]


def test_create_file_and_dir(tmp_path):
    client, root, pid = _setup(tmp_path)
    resp = client.post("/api/files/ops", json={
        "project_id": pid, "action": "create_file", "path": "new.py",
    })
    assert resp.status_code == 200, resp.text
    assert (root / "new.py").exists() and (root / "new.py").read_text() == ""

    resp = client.post("/api/files/ops", json={
        "project_id": pid, "action": "create_dir", "path": "pkg/newdir",
    })
    assert resp.status_code == 200, resp.text
    assert (root / "pkg" / "newdir").is_dir()

    # duplicate -> 409
    assert client.post("/api/files/ops", json={
        "project_id": pid, "action": "create_file", "path": "new.py",
    }).status_code == 409


def test_delete_file_and_recursive_dir(tmp_path):
    client, root, pid = _setup(tmp_path)
    resp = client.post("/api/files/ops", json={
        "project_id": pid, "action": "delete", "path": "file.txt",
    })
    assert resp.status_code == 200, resp.text
    assert not (root / "file.txt").exists()

    # recursive delete of a non-empty dir (VS Code behaviour)
    resp = client.post("/api/files/ops", json={
        "project_id": pid, "action": "delete", "path": "sub",
    })
    assert resp.status_code == 200, resp.text
    assert not (root / "sub").exists()


def test_guards_traversal_absolute_dotgit_missing(tmp_path):
    client, root, pid = _setup(tmp_path)
    for payload in (
        {"project_id": pid, "action": "delete", "path": "../outside.txt"},
        {"project_id": pid, "action": "delete", "path": "/etc/passwd"},
        {"project_id": pid, "action": "create_file", "path": ""},
        {"project_id": pid, "action": "yolo", "path": "x"},
    ):
        assert client.post("/api/files/ops", json=payload).status_code == 400, payload
    # .git is protected from tree deletes
    (root / ".git").mkdir(exist_ok=True)
    assert client.post("/api/files/ops", json={
        "project_id": pid, "action": "delete", "path": ".git",
    }).status_code == 409
    # missing target -> 404
    assert client.post("/api/files/ops", json={
        "project_id": pid, "action": "delete", "path": "ghost.txt",
    }).status_code == 404


def test_symlink_escape_is_400(tmp_path):
    client, root, pid = _setup(tmp_path)
    outside = tmp_path / "outside.txt"
    outside.write_text("secret", encoding="utf-8")
    (root / "link.txt").symlink_to(outside)
    # create/delete through the symlink resolves outside root -> rejected
    resp = client.post("/api/files/ops", json={
        "project_id": pid, "action": "delete", "path": "link.txt/../link.txt",
    })
    assert resp.status_code in (400, 404)
    # resolving the symlink target lands outside root -> escape rejection
    resp = client.post("/api/files/ops", json={
        "project_id": pid, "action": "create_file", "path": "link.txt",
    })
    assert resp.status_code == 400
    assert outside.exists()
