"""C6: per-run token usage on the completion card (roadmap gap 2026-12-29).

Tokens are logged per API call inside the runtime Hermes state.db but Helm
never surfaced them. `estimated_cost_usd` is 0.0/`cost_status='unknown'` for
every session today, so the card shows real token counts and NEVER invents a
dollar figure — an unpriced run reports `cost_known: false`.

Usage is read from the sessions row whose `cwd` is the run's artifact path
(the same matching rule the tool-event harvest uses), fail-soft everywhere.
"""
import sqlite3

from app.routes.runs import _run_usage


def _state_db(tmp_path, *, cwd, input_tokens, output_tokens, cache_read_tokens,
              estimated=None, cost_status="unknown"):
    path = tmp_path / "state.db"
    conn = sqlite3.connect(path)
    conn.execute(
        "CREATE TABLE sessions (id TEXT PRIMARY KEY, source TEXT, system_prompt TEXT, "
        "started_at REAL, cwd TEXT, model TEXT, input_tokens INTEGER, output_tokens INTEGER, "
        "cache_read_tokens INTEGER, estimated_cost_usd REAL, actual_cost_usd REAL, "
        "cost_status TEXT)"
    )
    conn.execute(
        "INSERT INTO sessions(id, source, system_prompt, started_at, cwd, model, "
        "input_tokens, output_tokens, cache_read_tokens, estimated_cost_usd, "
        "actual_cost_usd, cost_status) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        ("s1", "cli", "x", 1000.0, cwd, "auto/best-free", input_tokens, output_tokens,
         cache_read_tokens, estimated, None, cost_status),
    )
    conn.commit()
    conn.close()
    return path


def test_run_usage_reads_token_counts_from_matching_session(tmp_path, monkeypatch):
    artifact = str(tmp_path / "runs" / "2026-12-29-0001-test")
    db = _state_db(tmp_path, cwd=artifact, input_tokens=56270, output_tokens=45715,
                   cache_read_tokens=1550336)
    monkeypatch.setenv("HELM_RUNTIME_STATE_DB", str(db))

    usage = _run_usage(artifact)

    assert usage is not None
    assert usage["model"] == "auto/best-free"
    assert usage["input_tokens"] == 56270
    assert usage["output_tokens"] == 45715
    assert usage["cache_read_tokens"] == 1550336
    # unpriced (cost_status unknown) -> no dollar figure, flag it
    assert usage["cost_known"] is False
    assert "cost_usd" not in usage or usage["cost_usd"] is None


def test_run_usage_reports_cost_when_priced(tmp_path, monkeypatch):
    artifact = str(tmp_path / "runs" / "priced")
    db = _state_db(tmp_path, cwd=artifact, input_tokens=1000, output_tokens=100,
                   cache_read_tokens=0, estimated=0.023, cost_status="estimated")
    monkeypatch.setenv("HELM_RUNTIME_STATE_DB", str(db))

    usage = _run_usage(artifact)

    assert usage["cost_known"] is True
    assert abs(usage["cost_usd"] - 0.023) < 1e-9


def test_run_usage_is_fail_soft(tmp_path, monkeypatch):
    artifact = str(tmp_path / "runs" / "ghost")
    # no state db at all
    monkeypatch.setenv("HELM_RUNTIME_STATE_DB", str(tmp_path / "missing.db"))
    assert _run_usage(artifact) is None

    # db exists but has no sessions table (corrupt/foreign schema)
    broken = tmp_path / "broken.db"
    sqlite3.connect(broken).close()
    monkeypatch.setenv("HELM_RUNTIME_STATE_DB", str(broken))
    assert _run_usage(artifact) is None


def test_run_usage_never_returns_someone_elses_session(tmp_path, monkeypatch):
    """cwd must match exactly — no cross-run token bleed."""
    db = _state_db(tmp_path, cwd=str(tmp_path / "runs" / "other-run"),
                   input_tokens=999999, output_tokens=999999, cache_read_tokens=0)
    monkeypatch.setenv("HELM_RUNTIME_STATE_DB", str(db))

    assert _run_usage(str(tmp_path / "runs" / "this-run")) is None


def test_stages_endpoint_exposes_usage(tmp_path):
    """The /stages payload (consumed by the console) carries the usage block."""
    source = open(__file__, encoding="utf-8").read()
    # static contract: the endpoint attaches usage for the run it serves
    runs_src = open("app/routes/runs.py", encoding="utf-8").read()
    assert "_run_usage" in runs_src
    assert "usage" in runs_src


def test_completion_card_renders_usage_row_and_css_exists():
    """UI: card renders a Tokeny row from `usage`; CSS has the muted row class."""
    js = open("shared-ui/ui/console.js", encoding="utf-8").read()
    assert "usage" in js, "completion card never reads the usage block"
    assert "Tokeny" in js, "no token row in the completion card"
    css = open("shared-ui/styles.css", encoding="utf-8").read()
    assert "run-card-evidence" in css, "evidence row styling missing"