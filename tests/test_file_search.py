"""Workspace search backend (M-P1 G5): rg/grep inside the gated root."""
from tests.conftest import make_client


def _project(client, tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    (root / "pkg").mkdir()
    state = client.get("/api/state").json()
    project = state["projects"][0]
    client.app.state.allowed_source_roots = (root,)
    resp = client.put(
        f"/api/projects/{project['id']}/source-root", json={"source_root": str(root)}
    )
    assert resp.status_code == 200, resp.text
    return project["id"], root


def test_finds_literal_matches_with_line_numbers(tmp_path):
    client, _ = make_client(tmp_path)
    pid, root = _project(client, tmp_path)
    (root / "pkg" / "mod.py").write_text("def search_files():\n    pass\n", encoding="utf-8")
    (root / "other.py").write_text("x = 1\n", encoding="utf-8")
    body = client.get(
        "/api/files/search", params={"project_id": pid, "q": "search_files"}
    ).json()
    paths = [r["path"] for r in body["results"]]
    assert "pkg/mod.py" in paths
    hit = next(r for r in body["results"] if r["path"] == "pkg/mod.py")
    assert hit["line"] == 1
    assert "search_files" in hit["text"]


def test_no_match_returns_empty_list(tmp_path):
    client, _ = make_client(tmp_path)
    pid, root = _project(client, tmp_path)
    (root / "a.py").write_text("alpha", encoding="utf-8")
    body = client.get(
        "/api/files/search", params={"project_id": pid, "q": "zzz_missing"}
    ).json()
    assert body["results"] == []


def test_empty_query_is_400(tmp_path):
    client, _ = make_client(tmp_path)
    pid, _root = _project(client, tmp_path)
    resp = client.get("/api/files/search", params={"project_id": pid, "q": "   "})
    assert resp.status_code == 400


def test_limit_is_capped(tmp_path):
    client, _ = make_client(tmp_path)
    pid, root = _project(client, tmp_path)
    for i in range(250):
        (root / f"f{i}.py").write_text("needle\n", encoding="utf-8")
    body = client.get(
        "/api/files/search", params={"project_id": pid, "q": "needle", "limit": 9999}
    ).json()
    assert len(body["results"]) <= 200
    assert body["truncated"] is True
