"""Git actions for the tree (M-P1): commit+push and restore, gated like reads."""
import subprocess

from tests.conftest import make_client


def _repo_with_remote(tmp_path):
    remote = tmp_path / "remote.git"
    subprocess.run(["git", "init", "-q", "--bare", str(remote)], check=True)
    root = tmp_path / "repo"
    root.mkdir()
    subprocess.run(["git", "-C", str(root), "init", "-q", "-b", "main"], check=True)
    (root / "a.txt").write_text("v1", encoding="utf-8")
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(root), "-c", "user.email=t@t", "-c", "user.name=t",
                    "commit", "-qm", "base"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(root), "remote", "add", "origin", str(remote)], check=True)
    return root, remote


def _project(client, root):
    state = client.get("/api/state").json()
    project = state["projects"][0]
    client.app.state.allowed_source_roots = (root,)
    resp = client.put(
        f"/api/projects/{project['id']}/source-root", json={"source_root": str(root)}
    )
    assert resp.status_code == 200, resp.text
    return project["id"]


def test_commit_push_sends_changes_to_remote(tmp_path):
    client, _ = make_client(tmp_path)
    root, remote = _repo_with_remote(tmp_path)
    pid = _project(client, root)
    (root / "a.txt").write_text("v2 — edited in Helm", encoding="utf-8")

    resp = client.post("/api/files/git-action", json={
        "project_id": pid, "action": "commit_push", "message": "edit via Helm editor",
    })
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["pushed"] is True and body["sha"]

    # remote really received the commit
    out = subprocess.run(
        ["git", "-C", str(remote), "log", "main", "--oneline", "-1"],
        capture_output=True, text=True, check=True,
    ).stdout
    assert "edit via Helm editor" in out
    # working tree clean now
    status = subprocess.run(["git", "-C", str(root), "status", "--porcelain"],
                            capture_output=True, text=True, check=True).stdout
    assert status.strip() == ""


def test_commit_push_requires_message_and_changes(tmp_path):
    client, _ = make_client(tmp_path)
    root, _remote = _repo_with_remote(tmp_path)
    pid = _project(client, root)
    assert client.post("/api/files/git-action", json={
        "project_id": pid, "action": "commit_push",
    }).status_code == 400
    assert client.post("/api/files/git-action", json={
        "project_id": pid, "action": "commit_push", "message": "x",
    }).status_code == 409  # clean tree


def test_restore_reverts_tracked_but_keeps_untracked(tmp_path):
    client, _ = make_client(tmp_path)
    root, _remote = _repo_with_remote(tmp_path)
    pid = _project(client, root)
    (root / "a.txt").write_text("scratch edit", encoding="utf-8")
    (root / "new-file.txt").write_text("brand new", encoding="utf-8")

    resp = client.post("/api/files/git-action", json={"project_id": pid, "action": "restore"})
    assert resp.status_code == 200, resp.text
    assert (root / "a.txt").read_text(encoding="utf-8") == "v1"  # reverted
    assert (root / "new-file.txt").exists()  # untracked kept (conservative)
    assert resp.json()["untracked_remaining"] == 1


def test_unknown_action_is_400(tmp_path):
    client, _ = make_client(tmp_path)
    root, _remote = _repo_with_remote(tmp_path)
    pid = _project(client, root)
    assert client.post("/api/files/git-action", json={
        "project_id": pid, "action": "yolo",
    }).status_code == 400
