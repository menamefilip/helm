"""C1: review-gate evidence — failing test names + caused-by-run verdict.

The gate used to report only "N failing test(s) — needs your review", which
cannot distinguish "my change broke it" from "this was already broken" (run 32
waited 31 min in review on failures caused by a stale sandbox image). These
tests pin the deterministic evidence the gate now attaches.
"""
import json
import subprocess
import sys

from tests.conftest import make_client  # noqa: F401
from tests.test_run_lifecycle import _run_to_completion  # noqa: F401

from app.runtime_bridge import _assess_run_completion, _failure_details


def _git(cwd, *args):
    subprocess.run(
        [sys.executable, "-c", "pass"],
        cwd=cwd,
        check=False,
    )
    subprocess.run(
        ["git", "-C", str(cwd), *args],
        check=True,
        capture_output=True,
        text=True,
    )


def _repo(tmp_path):
    """Minimal git repo: one commit (base), then a working-tree edit."""
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True, capture_output=True)
    subprocess.run(
        ["git", "-C", str(repo), "config", "user.email", "t@t"], check=True, capture_output=True
    )
    subprocess.run(
        ["git", "-C", str(repo), "config", "user.name", "t"], check=True, capture_output=True
    )
    (repo / "app_mod.py").write_text("VALUE = 1\n", encoding="utf-8")
    (repo / "tests").mkdir()
    (repo / "tests" / "test_app.py").write_text("def test_ok():\n    assert True\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True, capture_output=True)
    subprocess.run(
        ["git", "-C", str(repo), "commit", "-qm", "base"], check=True, capture_output=True
    )
    base = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    return repo, base


FAILING_OUTPUT = "running tests\nFAILED tests/test_app.py::test_x - AssertionError\n2 failed, 3 passed in 0.1s\n"


class TestFailureDetailsEvidence:
    def test_failing_test_names_extracted_without_git(self):
        details = _failure_details(FAILING_OUTPUT)
        assert details["failing_tests"] == ["tests/test_app.py::test_x"]
        # No run/diff context => verdict unknown, never claimed pre-existing.
        assert "failures_look_preexisting" not in details

    def test_failures_preexisting_when_run_never_touched_them(self, tmp_path):
        """Run changed app_mod.py only; failing test lives in untouched file."""
        repo, base = _repo(tmp_path)
        (repo / "app_mod.py").write_text("VALUE = 2\n", encoding="utf-8")
        details = _failure_details(
            FAILING_OUTPUT,
            run={"base_commit": base},
            source_root=repo,
        )
        assert details["failures_look_preexisting"] is True
        assert details["changed_files"] == ["app_mod.py"]

    def test_failures_owned_by_run_when_it_edited_the_failing_file(self, tmp_path):
        repo, base = _repo(tmp_path)
        (repo / "tests" / "test_app.py").write_text(
            "def test_x():\n    raise AssertionError\n", encoding="utf-8"
        )
        details = _failure_details(
            FAILING_OUTPUT,
            run={"base_commit": base},
            source_root=repo,
        )
        assert details["failures_look_preexisting"] is False

    def test_assess_reason_carries_verdict(self, tmp_path):
        repo, base = _repo(tmp_path)
        (repo / "app_mod.py").write_text("VALUE = 3\n", encoding="utf-8")
        result = {"stdout": FAILING_OUTPUT, "stderr": ""}
        assessment = _assess_run_completion(
            result, run={"base_commit": base}, source_root=repo
        )
        assert assessment["auto_complete"] is False
        assert assessment["needs_attention"] is True
        assert "2 failing test(s)" in assessment["reason"]
        assert "likely pre-existing" in assessment["reason"]
        assert assessment["details"]["failing_tests"] == ["tests/test_app.py::test_x"]

    def test_assess_backward_compatible_without_run_context(self):
        """Default call (no run) keeps the original review semantics."""
        assessment = _assess_run_completion({"stdout": FAILING_OUTPUT, "stderr": ""})
        assert assessment["needs_attention"] is True
        assert assessment["reason"] == "2 failing test(s) — needs your review"


class TestAttentionDetailsApi:
    def test_stages_expose_parsed_details(self, tmp_path):
        client, _ = make_client(tmp_path)
        run = _run_to_completion(
            client, tmp_path, "flaky", "print('1 passed, 1 failed'); print('FAILED tests/test_x.py::test_y')"
        )
        stages = client.get(f"/api/runs/{run['id']}/stages").json()
        assert stages["needs_attention"] is True
        assert stages["attention_details"]["failing_tests"] == ["tests/test_x.py::test_y"]

    def test_needs_attention_endpoint_parses_details(self, tmp_path):
        client, _ = make_client(tmp_path)
        _run_to_completion(
            client, tmp_path, "flaky2", "print('2 failed'); print('FAILED tests/test_z.py::test_q')"
        )
        data = client.get("/api/runs/needs-attention").json()
        assert data["count"] >= 1
        assert data["runs"][0]["attention_details"]["failing_tests"] == [
            "tests/test_z.py::test_q"
        ]

    def test_approve_clears_gate_state(self, tmp_path):
        """Approving must clear reason+details — the card would otherwise keep
        showing a gate the run already passed."""
        client, _ = make_client(tmp_path)
        run = _run_to_completion(client, tmp_path, "flaky4", "print('1 failed')")
        client.post(f"/api/runs/{run['id']}/approve", json={"note": "checked"})
        stages = client.get(f"/api/runs/{run['id']}/stages").json()
        assert stages["needs_attention"] is False
        assert stages["attention_reason"] == ""
        assert stages["attention_details"] == {}

    def test_malformed_json_degrades_to_empty_dict(self, tmp_path):
        from app.db import connect
        from app.routes.runs import _parse_attention_details

        client, _ = make_client(tmp_path)
        run = _run_to_completion(client, tmp_path, "flaky3", "print('1 failed')")
        with connect(tmp_path / "workspace.db") as conn:
            conn.execute(
                "UPDATE runs SET attention_details = ? WHERE id = ?",
                ("{not json", run["id"]),
            )
        stages = client.get(f"/api/runs/{run['id']}/stages").json()
        assert stages["attention_details"] == {}
        assert stages["attention_reason"], "plain reason must survive bad details"
        assert _parse_attention_details({"attention_details": ""}) == {}
