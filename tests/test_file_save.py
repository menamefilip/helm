"""Save endpoint (M-P1 G2): gated writes with mtime conflict guard."""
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
    return project["id"], root


def test_save_writes_file_and_returns_new_mtime(tmp_path):
    client, _ = make_client(tmp_path)
    pid, root = _project(client, tmp_path)
    target = root / "pkg" / "mod.py"
    target.write_text("old", encoding="utf-8")
    opened = client.get(
        "/api/files/content", params={"project_id": pid, "path": "pkg/mod.py"}
    ).json()
    assert opened["mtime_ns"] == str(target.stat().st_mtime_ns)  # string: JS-safe

    resp = client.put("/api/files/content", json={
        "project_id": pid, "path": "pkg/mod.py", "content": "new content\n",
        "base_mtime": opened["mtime_ns"],
    })
    assert resp.status_code == 200, resp.text
    assert target.read_text(encoding="utf-8") == "new content\n"
    assert resp.json()["mtime_ns"] != opened["mtime_ns"]  # new mtime differs


def test_stale_base_mtime_is_409(tmp_path):
    client, _ = make_client(tmp_path)
    pid, root = _project(client, tmp_path)
    target = root / "mod.py"
    target.write_text("v1", encoding="utf-8")
    opened = client.get(
        "/api/files/content", params={"project_id": pid, "path": "mod.py"}
    ).json()
    # someone else edits the file after we loaded it
    target.write_text("foreign edit", encoding="utf-8")

    resp = client.put("/api/files/content", json={
        "project_id": pid, "path": "mod.py", "content": "my edit",
        "base_mtime": opened["mtime_ns"],
    })
    assert resp.status_code == 409
    assert target.read_text(encoding="utf-8") == "foreign edit"  # not overwritten


def test_rejects_traversal_and_binary_size(tmp_path):
    client, _ = make_client(tmp_path)
    pid, root = _project(client, tmp_path)
    (root / "a.txt").write_text("x", encoding="utf-8")
    resp = client.put("/api/files/content", json={
        "project_id": pid, "path": "../evil.txt", "content": "pwn",
    })
    assert resp.status_code == 400
    resp = client.put("/api/files/content", json={
        "project_id": pid, "path": "a.txt", "content": "x" * 1_000_001,
    })
    assert resp.status_code == 413


def test_missing_file_is_404(tmp_path):
    client, _ = make_client(tmp_path)
    pid, root = _project(client, tmp_path)
    resp = client.put("/api/files/content", json={
        "project_id": pid, "path": "ghost.py", "content": "x",
    })
    assert resp.status_code == 404


def test_content_must_be_string(tmp_path):
    client, _ = make_client(tmp_path)
    pid, _root = _project(client, tmp_path)
    resp = client.put("/api/files/content", json={"project_id": pid, "path": "a"})
    assert resp.status_code == 400
