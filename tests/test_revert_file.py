"""Per-file revert (M-P1 field request): return ONE file to HEAD.

Unlike undo_run_changes (whole base..worktree reverse-apply — refused when
commits landed after the run), this touches only the named file and can
never affect other files or commits.
"""
import subprocess

from tests.conftest import make_client


def _setup(tmp_path):
    client, _ = make_client(tmp_path)
    root = tmp_path / "repo"
    root.mkdir()
    subprocess.run(["git", "-C", str(root), "init", "-q", "-b", "main"], check=True)
    (root / "a.txt").write_text("HEAD version", encoding="utf-8")
    (root / "keep.txt").write_text("keep me", encoding="utf-8")
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(root), "-c", "user.email=t@t", "-c", "user.name=t",
                    "commit", "-qm", "base"], check=True, capture_output=True)

    state = client.get("/api/state").json()
    project = state["projects"][0]
    client.app.state.allowed_source_roots = (root,)
    resp = client.put(
        f"/api/projects/{project['id']}/source-root", json={"source_root": str(root)}
    )
    assert resp.status_code == 200, resp.text
    chat = client.post(f"/api/projects/{project['id']}/chats", json={"title": "revert"}).json()
    run = client.post(f"/api/chats/{chat['id']}/runs", json={"prompt": "x"}).json()
    return client, root, run["id"]


def test_reverts_only_the_named_file(tmp_path):
    client, root, run_id = _setup(tmp_path)
    (root / "a.txt").write_text("edited in Helm", encoding="utf-8")
    (root / "keep.txt").write_text("also edited", encoding="utf-8")

    resp = client.post(f"/api/runs/{run_id}/revert-file", json={"path": "a.txt"})
    assert resp.status_code == 200, resp.text
    assert (root / "a.txt").read_text(encoding="utf-8") == "HEAD version"
    assert (root / "keep.txt").read_text(encoding="utf-8") == "also edited"  # untouched


def test_untracked_file_is_409(tmp_path):
    client, root, run_id = _setup(tmp_path)
    (root / "brand-new.txt").write_text("never committed", encoding="utf-8")
    resp = client.post(f"/api/runs/{run_id}/revert-file", json={"path": "brand-new.txt"})
    assert resp.status_code == 409
    assert (root / "brand-new.txt").exists()


def test_traversal_is_400(tmp_path):
    client, root, run_id = _setup(tmp_path)
    assert client.post(f"/api/runs/{run_id}/revert-file",
                       json={"path": "../escape.txt"}).status_code == 400
    assert client.post(f"/api/runs/{run_id}/revert-file", json={"path": ""}).status_code == 400
