import os
import re
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "verify_dev.sh"


def test_preflight_only_writes_compact_report_under_configured_scratch(tmp_path):
    env = os.environ.copy()
    env["HELM_VERIFY_SCRATCH_ROOT"] = str(tmp_path)
    env["HELM_VERIFY_LIVE_DIR"] = str(tmp_path / "no-live-checkout")
    ledger_path = tmp_path / "task-ledger.md"
    ledger_path.write_text("# Task ledger\\n", encoding="utf-8")
    env["HELM_VERIFY_LEDGER"] = str(ledger_path)

    result = subprocess.run(
        ["bash", str(SCRIPT), "--preflight-only"],
        cwd=REPO,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    match = re.search(r"^Report: (.+)$", result.stdout, re.MULTILINE)
    assert match, result.stdout
    report_path = Path(match.group(1))
    assert report_path.is_file()
    assert report_path.is_relative_to(tmp_path)
    report = report_path.read_text(encoding="utf-8")
    assert "Mode: preflight-only" in report
    assert re.search(r"^Dev HEAD: [0-9a-f]{40}$", report, re.MULTILINE)
    assert f"Task ledger: {ledger_path}" in report
    assert "Live checkout: unavailable" in report
    assert "Tests: skipped" in report
    assert not (tmp_path / "db" / "workspace.db").exists()


def test_http_smoke_is_pinned_to_local_dev_port():
    source = SCRIPT.read_text(encoding="utf-8")

    assert 'DEV_URL="http://127.0.0.1:8791"' in source
    assert 'verify_dev_http.py' in source
    assert "HELM_DEV_URL" not in source


def test_help_lists_read_only_optional_http_smoke():
    result = subprocess.run(
        ["bash", str(SCRIPT), "--help"],
        cwd=REPO,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0
    assert "--preflight-only" in result.stdout
    assert "--http-smoke" in result.stdout
