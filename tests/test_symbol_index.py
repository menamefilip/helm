"""Tests for prompt-targeted symbol lookup (M22).

Origin: a scan of the 2026-08-18 sessions found that *locating* code, not
changing it, dominated token spend -- 58 of 106 `terminal` calls were
`grep`/`sed -n` used purely to find where a symbol lived, and `app/main.py`
alone was touched 41 times. Together with `read_file`, code lookup accounted for
~59 % of all tool output entering context (~75k of ~123k tokens).

Root cause was not the monolith: `docs/FILE_INDEX.md` was hand-written, 52 days
stale (claimed 2279 lines for a 3438-line file) and listed symbol *names*
without *line numbers*, so knowing a symbol existed did not say where to read it.

First attempt at a fix was wrong and this test suite exists partly to stop it
recurring: injecting the whole generated index as a 7th project map doc failed,
because map docs are capped at 2500 chars -- only 11 % of the 21,922-char index
survived and `shared-ui/app.js` fell off entirely. A static doc cannot carry 430
symbols within the budget.

Correct shape: select symbols relevant to *this prompt*, the same way
`load_retrieved_context_chunks` selects chunks. A handful of lines with exact
offsets replaces a grep round-trip.
"""
from __future__ import annotations

from pathlib import Path

from app.workspace import load_symbol_index, render_symbol_index


def _make_repo(tmp_path: Path) -> Path:
    """Minimal repo with a Python and a JS file, mirroring the real layout."""
    app = tmp_path / "app"
    app.mkdir()
    (app / "main.py").write_text(
        "\n".join(
            [
                "import os",
                "",
                "",
                "def _auto_run_summary(conn, run, result):",
                "    return None",
                "",
                "",
                "def _assess_run_completion(conn, run):",
                "    return 'review'",
                "",
                "",
                "class RunCreate:",
                "    pass",
                "",
            ]
        ),
        encoding="utf-8",
    )
    ui = tmp_path / "shared-ui"
    ui.mkdir()
    (ui / "app.js").write_text(
        "\n".join(
            [
                "  async function renderFolderTree(selectPath) {",
                "    return 1;",
                "  }",
                "",
                "  function folderTreeRow(entry) {",
                "    return 2;",
                "  }",
            ]
        ),
        encoding="utf-8",
    )
    return tmp_path


def test_symbol_lookup_finds_python_symbol_with_line_number(tmp_path):
    """The whole point: return an exact offset so grep is unnecessary."""
    root = _make_repo(tmp_path)
    hits = load_symbol_index(root, "oprav _auto_run_summary aby nefabrikoval changes")

    names = {hit["name"] for hit in hits}
    assert "_auto_run_summary" in names, f"target symbol not found, got {names}"

    hit = next(h for h in hits if h["name"] == "_auto_run_summary")
    assert hit["line"] == 4, f"expected line 4, got {hit['line']}"
    assert hit["path"] == "app/main.py"
    assert int(hit["span"]) >= 1


def test_symbol_lookup_finds_js_symbol(tmp_path):
    """shared-ui/app.js must be covered -- it fell off entirely in the first attempt."""
    root = _make_repo(tmp_path)
    hits = load_symbol_index(root, "uprav renderFolderTree v lavom paneli")

    names = {hit["name"] for hit in hits}
    assert "renderFolderTree" in names, f"JS symbol not found, got {names}"
    hit = next(h for h in hits if h["name"] == "renderFolderTree")
    assert hit["path"] == "shared-ui/app.js"
    assert hit["line"] == 1


def test_symbol_lookup_is_bounded(tmp_path):
    """Must stay small: this replaces grep, it must not become a second bloat source."""
    root = _make_repo(tmp_path)
    hits = load_symbol_index(root, "run summary completion folder tree render row create", max_symbols=3)
    assert len(hits) <= 3, f"lookup returned {len(hits)} symbols, cap not honoured"


def test_symbol_lookup_returns_nothing_for_unrelated_prompt(tmp_path):
    """An informational prompt must not drag code into context."""
    root = _make_repo(tmp_path)
    assert load_symbol_index(root, "ahoj ako sa mas") == []


def test_render_symbol_index_gives_actionable_read_instruction(tmp_path):
    """Rendered form must tell the agent exactly how to read, not just what exists."""
    root = _make_repo(tmp_path)
    hits = load_symbol_index(root, "_auto_run_summary")
    text = render_symbol_index(hits)

    assert "_auto_run_summary" in text
    assert "app/main.py" in text
    assert "offset=4" in text, f"no actionable offset in rendered output:\n{text}"
    assert "read_file" in text


def test_render_symbol_index_empty_is_empty_string(tmp_path):
    """No hits must cost zero tokens, not an empty header."""
    assert render_symbol_index([]) == ""
