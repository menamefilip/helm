"""Git status chip backend (M-P1 G4): branch + dirty counts per project."""
import subprocess

from tests.conftest import make_client


def _project(client, tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    state = client.get("/api/state").json()
    project = state["projects"][0]
    client.app.state.allowed_source_roots = (root,)
    resp = client.put(
        f"/api/projects/{project['id']}/source-root", json={"source_root": str(root)}
    )
    assert resp.status_code == 200, resp.text
    return project["id"], root


def _git(cwd, *args):
    subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True)


def test_reports_branch_and_dirty_counts(tmp_path):
    client, _ = make_client(tmp_path)
    pid, root = _project(client, tmp_path)
    _git(root, "init", "-b", "main")
    (root / "a.txt").write_text("one", encoding="utf-8")
    _git(root, "add", "a.txt")
    _git(root, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-m", "init")
    # one modified, one staged, one untracked
    (root / "a.txt").write_text("two", encoding="utf-8")
    (root / "b.txt").write_text("staged", encoding="utf-8")
    _git(root, "add", "b.txt")
    (root / "c.txt").write_text("new", encoding="utf-8")

    resp = client.get("/api/files/git-status", params={"project_id": pid})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["available"] is True
    assert body["branch"] == "main"
    assert body["modified"] == 1
    assert body["staged"] == 1
    assert body["untracked"] == 1
    assert body["dirty"] is True


def test_clean_repo_reports_not_dirty(tmp_path):
    client, _ = make_client(tmp_path)
    pid, root = _project(client, tmp_path)
    _git(root, "init", "-b", "main")
    (root / "a.txt").write_text("one", encoding="utf-8")
    _git(root, "add", "a.txt")
    _git(root, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-m", "init")
    body = client.get("/api/files/git-status", params={"project_id": pid}).json()
    assert body["dirty"] is False
    assert body["modified"] == body["staged"] == body["untracked"] == 0


def test_non_repo_root_is_unavailable(tmp_path):
    client, _ = make_client(tmp_path)
    pid, root = _project(client, tmp_path)  # no git init here
    body = client.get("/api/files/git-status", params={"project_id": pid}).json()
    assert body == {"available": False}
