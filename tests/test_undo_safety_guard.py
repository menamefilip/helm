"""Undo safety guard: refuse reverse-apply when commits landed after the run.

Field bug 2026-12-28: pressing Undo in the diff panel reversed
`git diff base_commit..worktree` and wiped ten commits from the working
tree (HEAD intact, files back to yesterday). The endpoint must 409 when
HEAD moved past base_commit.
"""
import subprocess

from tests.conftest import make_client


def test_undo_refused_when_commits_landed_after_run(tmp_path):
    client, _ = make_client(tmp_path)
    root = tmp_path / "repo"
    root.mkdir()
    subprocess.run(["git", "-C", str(root), "init", "-q", "-b", "main"], check=True)
    (root / "a.txt").write_text("base", encoding="utf-8")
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

    chat = client.post(f"/api/projects/{project['id']}/chats", json={"title": "undo guard"}).json()
    run = client.post(f"/api/chats/{chat['id']}/runs", json={"prompt": "x"}).json()

    # commit AFTER the run was created -> reverse-apply would wipe it
    (root / "b.txt").write_text("later commit", encoding="utf-8")
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(root), "-c", "user.email=t@t", "-c", "user.name=t",
                    "commit", "-qm", "later work"], check=True, capture_output=True)

    resp = client.post(f"/api/runs/{run['id']}/undo")
    assert resp.status_code == 409, resp.text
    assert "commit(s) were made after this run" in resp.json()["detail"]
    # the later commit survived on disk
    assert (root / "b.txt").read_text(encoding="utf-8") == "later commit"
