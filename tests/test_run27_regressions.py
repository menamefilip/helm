"""Regression tests from runtime agent field-run 27 post-mortem (2026-12-28).

Three bugs found while a 19-minute runtime run "looked stuck":
1. startLiveProgressPolling() body was deleted in M26 — console froze after
   the first fetch while the run kept going.
2. POST /runtime/stop reported process_stopped=false (uvicorn --reload wipes
   the in-memory Popen handle) and left the run status='running' forever.
3. Hybrid retrieval served chunks from the GENERATED shared-ui/app.js bundle
   (145 kB, line numbers matching no file on disk) — 7 of 8 chunks — so the
   agent grepped instead of editing, wasting the run (41 search_files).
"""
from pathlib import Path

from app.runtime_bridge import _RUNTIME_PIDFILE, _pid_alive, runtime_process_pid
from app.workspace import HYBRID_RETRIEVAL_PATHS, load_retrieved_context_chunks

UI_DIR = Path(__file__).resolve().parents[1] / "shared-ui" / "ui"
VIEW_JS = UI_DIR / "view.js"


class TestLivePollingBodyExists:
    def test_start_live_progress_polling_is_not_a_stub(self):
        src = VIEW_JS.read_text(encoding="utf-8")
        start = src.index("function startLiveProgressPolling")
        body = src[start : src.index("function stopLiveProgressPolling", start)]
        # M26 shipped `stopLiveProgressPolling();` and nothing else — the
        # interval that refreshed the console was gone.
        assert "setInterval" in body, "live polling body was emptied again"
        assert "refreshLatestRun" in body

    def test_it_refuses_to_stack_intervals(self):
        src = VIEW_JS.read_text(encoding="utf-8")
        start = src.index("function startLiveProgressPolling")
        body = src[start : src.index("function stopLiveProgressPolling", start)]
        assert "if (liveProgressTimer" in body


class TestRetrievalServesSourcesNotBundle:
    def test_bundle_not_in_retrieval_paths(self):
        assert "shared-ui/app.js" not in HYBRID_RETRIEVAL_PATHS

    def test_glob_paths_present(self):
        assert any("*" in rel for rel in HYBRID_RETRIEVAL_PATHS)

    def test_chunks_point_at_real_editable_sources(self, tmp_path):
        # tiny workspace mirroring the repo shape
        ui = tmp_path / "shared-ui" / "ui"
        ui.mkdir(parents=True)
        (ui / "view.js").write_text(
            "const workspaceTab = 1;\nfunction startRuntimePolling() {\n  const tick = setInterval(refreshLatestRun, 2500);\n}\n",
            encoding="utf-8",
        )
        (tmp_path / "shared-ui" / "app.js").write_text(
            "// generated bundle\nconst workspaceTab = 1;\n" * 50, encoding="utf-8"
        )
        chunks = load_retrieved_context_chunks(
            tmp_path, "workspace tab a runtime polling", max_chunks=8
        )
        assert chunks, "expected retrieval hits in the mirror workspace"
        assert all(c["path"] != "shared-ui/app.js" for c in chunks)
        assert any(c["path"].startswith("shared-ui/ui/") for c in chunks)


class TestPidFallbackForStop:
    def test_pid_roundtrip(self, monkeypatch, tmp_path):
        monkeypatch.setattr(
            "app.runtime_bridge._RUNTIME_PIDFILE",
            str(tmp_path / "helm-runtime-{run_id}.pid"),
        )
        assert runtime_process_pid(42) is None
        (tmp_path / "helm-runtime-42.pid").write_text("99999999", encoding="utf-8")
        assert runtime_process_pid(42) == 99999999

    def test_garbage_pidfile(self, monkeypatch, tmp_path):
        monkeypatch.setattr(
            "app.runtime_bridge._RUNTIME_PIDFILE",
            str(tmp_path / "helm-runtime-{run_id}.pid"),
        )
        (tmp_path / "helm-runtime-1.pid").write_text("not-a-pid", encoding="utf-8")
        assert runtime_process_pid(1) is None

    def test_pid_alive_of_self(self):
        import os

        assert _pid_alive(os.getpid()) is True
        # very likely unused pid
        assert _pid_alive(2**22 - 1) in (False, True)  # bounded probe, no crash

    def test_stop_endpoint_finalises_run(self, tmp_path):
        """Stop must move status out of 'running' even when no process handle
        exists in this process (post-reload case: _active_processes empty)."""
        from app.db import connect
        from tests.conftest import _any_project, make_client

        client, _workspace = make_client(tmp_path)
        project = _any_project(client)
        state = client.get("/api/state", params={"mode": project.get("mode_default") or "sideproject"}).json()
        live = next(p for p in state["projects"] if p["id"] == project["id"])
        chat_id = live["chats"][0]["id"]
        run = client.post(
            f"/api/chats/{chat_id}/runs",
            json={"mode": "sideproject", "prompt": "stop me"},
        ).json()
        with connect(client.app.state.db_path) as conn:
            conn.execute(
                "UPDATE runs SET status = 'running', current_stage = 'execute', stage_status = 'active' WHERE id = ?",
                (run["id"],),
            )
            conn.commit()
        resp = client.post(f"/api/runs/{run['id']}/runtime/stop")
        assert resp.status_code == 202
        body = resp.json()
        assert body["run"]["status"] == "cancelled"
        assert body["run"]["stage_status"] == "done"
        # second stop is a clean 409, not a crash
        assert client.post(f"/api/runs/{run['id']}/runtime/stop").status_code == 409
