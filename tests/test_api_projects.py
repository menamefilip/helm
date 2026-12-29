"""DOMAIN tests (split from tests/test_api.py 2026-12-27, behaviour-preserving)."""
import json
import os
from pathlib import Path
import sys
import time

from fastapi.testclient import TestClient

from app.db import connect, init_db
from app.main import create_app, _source_root_sandbox_environment, _runtime_command
from app.workspace import PROJECT_MAP_DOC_PATHS, load_retrieved_context_chunks, render_retrieved_context

from tests.conftest import make_client, wait_for_run_status, _any_project, _make_runtime_state_db

def test_can_create_new_chat_inside_project(tmp_path):
    client, _ = make_client(tmp_path)
    helm_project = next(project for project in client.get("/api/state").json()["projects"] if project["slug"] == "helm")

    created = client.post(f"/api/projects/{helm_project['id']}/chats", json={"title": "M8 UX test", "mode": "sideproject"})

    assert created.status_code == 201
    chat = created.json()
    assert chat["title"] == "M8 UX test"
    assert chat["mode"] == "sideproject"
    state = client.get("/api/state", params={"mode": "sideproject"}).json()
    helm = next(project for project in state["projects"] if project["slug"] == "helm")
    assert "M8 UX test" in [row["title"] for row in helm["chats"]]


def test_can_create_project_with_workspace_folder_for_mode(tmp_path):
    client, workspace_root = make_client(tmp_path)

    created = client.post(
        "/api/projects",
        json={"name": "Matika maturita", "mode_default": "learning", "description": "Školský workspace"},
    )

    assert created.status_code == 201
    project = created.json()
    assert project["slug"] == "matika-maturita"
    assert project["mode_default"] == "learning"
    assert project["root_path"] == str(workspace_root / "domains" / "school" / "active" / "matika-maturita")
    assert (workspace_root / "domains" / "school" / "active" / "matika-maturita" / "CONTEXT.md").exists()
    state = client.get("/api/state", params={"mode": "learning"}).json()
    assert "matika-maturita" in [row["slug"] for row in state["projects"]]
    new_project = next(row for row in state["projects"] if row["slug"] == "matika-maturita")
    assert [chat["title"] for chat in new_project["chats"]] == ["Main"]


def test_create_project_ignores_client_supplied_root_path(tmp_path):
    client, workspace_root = make_client(tmp_path)

    created = client.post(
        "/api/projects",
        json={"name": "Unsafe Root", "mode_default": "work", "root_path": "/tmp/../../etc"},
    )

    assert created.status_code == 201
    project = created.json()
    assert project["root_path"] == str(workspace_root / "domains" / "ai-it" / "active" / "unsafe-root")
    assert ".." not in project["root_path"]


def test_init_db_adds_source_root_to_existing_projects_table(tmp_path):
    db_path = tmp_path / "legacy-workspace.db"
    with connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE projects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                slug TEXT NOT NULL UNIQUE,
                description TEXT NOT NULL DEFAULT '',
                root_path TEXT NOT NULL DEFAULT '',
                mode_default TEXT NOT NULL DEFAULT 'work',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.execute("INSERT INTO projects(name, slug, root_path) VALUES ('Legacy', 'legacy', '/managed/legacy')")

    init_db(db_path)

    with connect(db_path) as conn:
        columns = {row["name"] for row in conn.execute("PRAGMA table_info(projects)")}
        project = conn.execute("SELECT source_root FROM projects WHERE slug = 'legacy'").fetchone()
    assert "source_root" in columns
    assert project["source_root"] == ""


def test_project_source_root_persists_separately_and_drives_workspace_tree(tmp_path):
    source_root = tmp_path / "allowed-repo"
    (source_root / "app").mkdir(parents=True)
    (source_root / "app" / "main.py").write_text("repo", encoding="utf-8")
    client, managed_root = make_client(tmp_path, allowed_source_roots=[source_root])
    project = next(item for item in client.get("/api/state").json()["projects"] if item["slug"] == "helm")
    managed_project_root = project["root_path"]

    updated = client.put(
        f"/api/projects/{project['id']}/source-root",
        json={"source_root": str(source_root)},
    )

    assert updated.status_code == 200
    assert updated.json()["source_root"] == str(source_root.resolve())
    assert updated.json()["root_path"] == managed_project_root
    tree = client.get("/api/workspace/tree", params={"project_id": project["id"]})
    assert tree.status_code == 200
    assert tree.json()["root"] == str(source_root.resolve())
    assert "app/main.py" in {entry["path"] for entry in tree.json()["entries"]}
    assert tree.json()["root"] != str(managed_root)

    restarted, _ = make_client(tmp_path, allowed_source_roots=[source_root])
    persisted = next(item for item in restarted.get("/api/state").json()["projects"] if item["id"] == project["id"])
    assert persisted["source_root"] == str(source_root.resolve())
    assert persisted["root_path"] == managed_project_root


def test_source_root_rejects_unallowlisted_and_traversal_paths(tmp_path):
    allowed = tmp_path / "approved-repo"
    allowed.mkdir()
    outside = tmp_path / "outside-repo"
    outside.mkdir()
    client, _ = make_client(tmp_path, allowed_source_roots=[allowed])
    project = next(item for item in client.get("/api/state").json()["projects"] if item["slug"] == "helm")

    unapproved = client.put(
        f"/api/projects/{project['id']}/source-root",
        json={"source_root": str(outside)},
    )
    traversal = client.put(
        f"/api/projects/{project['id']}/source-root",
        json={"source_root": f"{allowed}/../{allowed.name}"},
    )

    assert unapproved.status_code == 403
    assert traversal.status_code == 400
    unchanged = next(item for item in client.get("/api/state").json()["projects"] if item["id"] == project["id"])
    assert unchanged["source_root"] == ""


def test_workspace_tree_hides_symlinks_that_escape_source_root(tmp_path):
    source_root = tmp_path / "allowed-repo"
    source_root.mkdir()
    external = tmp_path / "outside"
    external.mkdir()
    (external / "secret.txt").write_text("outside", encoding="utf-8")
    (source_root / "escape").symlink_to(external, target_is_directory=True)
    client, _ = make_client(tmp_path, allowed_source_roots=[source_root])
    project = next(item for item in client.get("/api/state").json()["projects"] if item["slug"] == "helm")
    attached = client.put(
        f"/api/projects/{project['id']}/source-root",
        json={"source_root": str(source_root)},
    )
    assert attached.status_code == 200

    tree = client.get("/api/workspace/tree", params={"project_id": project["id"]})

    assert tree.status_code == 200
    assert "escape" not in {entry["path"] for entry in tree.json()["entries"]}
    assert "escape/secret.txt" not in {entry["path"] for entry in tree.json()["entries"]}


def test_workspace_tree_rejects_traversal_segments_inside_source_root(tmp_path):
    source_root = tmp_path / "allowed-repo"
    (source_root / "app").mkdir(parents=True)
    (source_root / "docs").mkdir()
    client, _ = make_client(tmp_path, allowed_source_roots=[source_root])
    project = next(item for item in client.get("/api/state").json()["projects"] if item["slug"] == "helm")
    attached = client.put(
        f"/api/projects/{project['id']}/source-root",
        json={"source_root": str(source_root)},
    )
    assert attached.status_code == 200

    response = client.get(
        "/api/workspace/tree",
        params={"project_id": project["id"], "path": "app/../docs"},
    )

    assert response.status_code == 400


def test_source_root_project_runtime_is_blocked_without_verified_sandbox(tmp_path):
    source_root = tmp_path / "allowed-repo"
    source_root.mkdir()
    marker = tmp_path / "runtime-was-launched"
    fake_runtime = tmp_path / "fake_runtime.py"
    fake_runtime.write_text(
        "from pathlib import Path\n"
        f"Path({str(marker)!r}).write_text('ran', encoding='utf-8')\n",
        encoding="utf-8",
    )
    client, _ = make_client(
        tmp_path,
        runtime_command=[sys.executable, str(fake_runtime)],
        allowed_source_roots=[source_root],
        source_root_sandbox_ready=False,
    )
    project = next(item for item in client.get("/api/state").json()["projects"] if item["slug"] == "helm")
    chat_id = project["chats"][0]["id"]
    attached = client.put(
        f"/api/projects/{project['id']}/source-root",
        json={"source_root": str(source_root)},
    )
    assert attached.status_code == 200
    run = client.post(f"/api/chats/{chat_id}/runs", json={"prompt": "try isolated source run"}).json()

    started = client.post(f"/api/runs/{run['id']}/runtime/start", json={"timeout_seconds": 10})
    if started.status_code == 202:
        wait_for_run_status(client, run["id"], "review")

    assert started.status_code == 409
    assert not marker.exists()


def test_source_root_runtime_receives_scoped_docker_mounts(tmp_path, monkeypatch):
    source_root = tmp_path / "allowed-repo"
    source_root.mkdir()
    capture = tmp_path / "sandbox-runtime-env.json"
    fake_runtime = tmp_path / "capture_sandbox_env.py"
    keys = (
        "TERMINAL_ENV", "TERMINAL_CWD", "TERMINAL_DOCKER_VOLUMES",
        "TERMINAL_DOCKER_IMAGE", "TERMINAL_DOCKER_NETWORK",
        "TERMINAL_DOCKER_PERSIST_ACROSS_PROCESSES", "TERMINAL_CONTAINER_PERSISTENT",
        "TERMINAL_DOCKER_RUN_AS_HOST_USER", "TERMINAL_CONTAINER_MEMORY",
        "HELM_SOURCE_ROOT", "HELM_ARTIFACT_CONTAINER_PATH", "HELM_INPUT_PATH",
    )
    fake_runtime.write_text(
        "import json, os\nfrom pathlib import Path\n"
        f"keys = {keys!r}\n"
        f"Path(os.environ['HELM_TEST_CAPTURE']).write_text(json.dumps({{k: os.environ.get(k) for k in keys}}), encoding='utf-8')\n"
        "print('sandbox env captured')\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("HELM_TEST_CAPTURE", str(capture))
    client, workspace_root = make_client(
        tmp_path,
        runtime_command=[sys.executable, "-c", "print('ordinary runtime')"],
        source_root_runtime_command=[sys.executable, str(fake_runtime)],
        source_root_sandbox_ready=True,
        allowed_source_roots=[source_root],
    )
    project = next(item for item in client.get("/api/state").json()["projects"] if item["slug"] == "helm")
    attached = client.put(
        f"/api/projects/{project['id']}/source-root",
        json={"source_root": str(source_root)},
    )
    assert attached.status_code == 200
    chat_id = project["chats"][0]["id"]
    run = client.post(f"/api/chats/{chat_id}/runs", json={"prompt": "verify sandbox env"}).json()

    started = client.post(f"/api/runs/{run['id']}/runtime/start", json={"timeout_seconds": 10})
    assert started.status_code == 202
    wait_for_run_status(client, run["id"], "review")
    env = json.loads(capture.read_text(encoding="utf-8"))
    source = str(source_root.resolve())
    artifact = str(Path(run["artifact_path"]).resolve())

    # Host-side runtime subprocess always receives the Helm run context.
    assert env["HELM_INPUT_PATH"] == str(Path(run["artifact_path"]) / "input.md")

    # The Docker sandbox env/mounts are injected by the terminal backend, not the host
    # process, so assert them on the function that builds them instead of the child env.
    sandbox_env = _source_root_sandbox_environment(run, Path(source), Path(artifact))
    mounts = json.loads(sandbox_env["TERMINAL_DOCKER_VOLUMES"])
    container_env = json.loads(sandbox_env["TERMINAL_DOCKER_ENV"])
    assert sandbox_env["TERMINAL_ENV"] == "docker"
    assert sandbox_env["TERMINAL_CWD"] == "/workspace"
    assert sandbox_env["TERMINAL_DOCKER_IMAGE"] == "helmdev-source-sandbox:m28-1"
    assert sandbox_env["TERMINAL_DOCKER_NETWORK"] == "false"
    assert sandbox_env["TERMINAL_DOCKER_PERSIST_ACROSS_PROCESSES"] == "false"
    assert sandbox_env["TERMINAL_CONTAINER_PERSISTENT"] == "false"
    assert sandbox_env["TERMINAL_DOCKER_RUN_AS_HOST_USER"] == "true"
    assert sandbox_env["TERMINAL_CONTAINER_MEMORY"] == "1024"
    # Review hardening: pin every TERMINAL_DOCKER_* knob so a polluted parent env
    # cannot widen the sandbox (extra args/volumes/forwarded env) for the child.
    assert sandbox_env["TERMINAL_DOCKER_FORWARD_ENV"] == "[]"
    assert sandbox_env["TERMINAL_DOCKER_EXTRA_ARGS"] == "[]"
    assert sandbox_env["TERMINAL_DOCKER_SHARED_CONTAINER_KEY"] == ""
    assert sandbox_env["TERMINAL_DOCKER_SHM_SIZE"] == "64m"
    assert container_env["HELM_SOURCE_ROOT"] == "/workspace"
    assert container_env["HELM_ARTIFACT_CONTAINER_PATH"] == "/run-artifacts"
    assert container_env["HELM_INPUT_PATH"] == str(Path(artifact) / "input.md")
    expected_mounts = [
        f"{source}:/workspace:rw",
        f"{source}:{source}:rw",
    ]
    host_mirror = Path.home() / "ObsidianVault" / "helm" / "ui"
    if host_mirror.is_dir():
        # UI mirror mount: lets the sandboxed run's sync step reach the
        # mirror whose expected path under HOME=/ is /ObsidianVault/helm/ui.
        expected_mounts.append(f"{host_mirror}:/ObsidianVault/helm/ui:rw")
    expected_mounts += [
        f"{artifact}:/run-artifacts:rw",
        f"{artifact}:{artifact}:rw",
    ]
    assert mounts == expected_mounts
    assert workspace_root / "runs" in Path(run["artifact_path"]).parents


def test_source_root_cannot_change_while_runtime_is_active(tmp_path):
    source_root = tmp_path / "allowed-repo"
    source_root.mkdir()
    fake_runtime = tmp_path / "sleepy_runtime.py"
    fake_runtime.write_text("import time\n"
                            "time.sleep(5)\n"
                            "print('finished')\n", encoding="utf-8")
    client, _ = make_client(
        tmp_path,
        runtime_command=[sys.executable, str(fake_runtime)],
        allowed_source_roots=[source_root],
    )
    project = next(item for item in client.get("/api/state").json()["projects"] if item["slug"] == "helm")
    chat_id = project["chats"][0]["id"]
    run = client.post(f"/api/chats/{chat_id}/runs", json={"prompt": "long existing run"}).json()
    started = client.post(f"/api/runs/{run['id']}/runtime/start", json={"timeout_seconds": 10})
    assert started.status_code == 202

    updated = client.put(
        f"/api/projects/{project['id']}/source-root",
        json={"source_root": str(source_root)},
    )
    if updated.status_code == 200:
        wait_for_run_status(client, run["id"], "review", timeout=8)

    assert updated.status_code == 409
    unchanged = next(item for item in client.get("/api/state").json()["projects"] if item["id"] == project["id"])
    assert unchanged["source_root"] == ""
    wait_for_run_status(client, run["id"], "review", timeout=8)


def test_create_chat_uses_project_mode_even_if_client_sends_other_mode(tmp_path):
    client, _ = make_client(tmp_path)
    helm_project = next(project for project in client.get("/api/state").json()["projects"] if project["slug"] == "helm")

    created = client.post(f"/api/projects/{helm_project['id']}/chats", json={"title": "Cross mode attempt", "mode": "learning"})

    assert created.status_code == 201
    assert created.json()["mode"] == "sideproject"
    side_state = client.get("/api/state", params={"mode": "sideproject"}).json()
    helm = next(project for project in side_state["projects"] if project["slug"] == "helm")
    assert "Cross mode attempt" in [chat["title"] for chat in helm["chats"]]


def test_can_create_and_list_chat_messages(tmp_path):
    client, _ = make_client(tmp_path)
    state = client.get("/api/state").json()
    chat_id = state["projects"][0]["chats"][0]["id"]

    created = client.post(
        f"/api/chats/{chat_id}/messages",
        json={"role": "user", "content": "Skontroluj platformio.ini"},
    )

    assert created.status_code == 201
    assert created.json()["content"] == "Skontroluj platformio.ini"

    listed = client.get(f"/api/chats/{chat_id}/messages")
    assert listed.status_code == 200
    assert [m["content"] for m in listed.json()["messages"]] == ["Skontroluj platformio.ini"]


def test_workspace_tree_bootstraps_helm_structure(tmp_path):
    client, workspace_root = make_client(tmp_path)

    response = client.get("/api/workspace/tree")

    assert response.status_code == 200
    data = response.json()
    assert data["root"] == str(workspace_root)
    paths = {item["path"] for item in data["items"]}
    assert "system/policies/tutor-ai.md" not in paths
    assert "system/stages/tutor-task.md" not in paths
    assert "domains/school/CONTEXT.md" in paths
    assert "domains/ai-it/CONTEXT.md" in paths
    assert "runs" in paths


