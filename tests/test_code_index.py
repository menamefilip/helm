"""Tests for the generated code index (M22).

Origin: a scan of the 2026-08-18 sessions showed that locating code dominated
token spend -- 58 of 106 `terminal` calls were `grep`/`sed -n` used only to find
where something lived, and `app/main.py` was accessed 41 times. Root cause was
not the monolith but `docs/FILE_INDEX.md` being hand-written, 52 days stale
(2279 lines claimed vs 3438 actual), and carrying no line numbers.

These tests pin the two properties that make the index trustworthy:
generated-not-hand-edited, and line numbers that actually resolve.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "generate_code_index.py"
INDEX = ROOT / "docs" / "CODE_INDEX.md"


def test_code_index_exists_and_is_current():
    """--check must pass, i.e. the committed index matches the source tree.

    This is the whole point: a stale index sends the agent back to grep.
    """
    result = subprocess.run(
        [sys.executable, str(SCRIPT), "--check"],
        capture_output=True,
        text=True,
        cwd=ROOT,
    )
    assert result.returncode == 0, f"code index is stale: {result.stdout}{result.stderr}"


def test_code_index_reports_accurate_line_counts():
    """Line counts must match reality -- the exact failure of FILE_INDEX.md."""
    content = INDEX.read_text(encoding="utf-8")
    actual = len((ROOT / "app" / "main.py").read_text(encoding="utf-8").splitlines())
    assert f"`app/main.py` — {actual:,} lines" in content, (
        "indexed line count does not match the real file"
    )


def test_code_index_line_numbers_resolve_to_the_symbol():
    """A symbol's recorded line must actually contain its definition.

    Without this, the index looks useful but sends reads to the wrong offset,
    which is worse than no index at all.
    """
    import re

    content = INDEX.read_text(encoding="utf-8")
    current_file: str | None = None
    checked = 0

    for line in content.splitlines():
        header = re.match(r"^## `([^`]+)`", line)
        if header:
            current_file = header.group(1)
            continue
        entry = re.match(r"^- `([^`]+)` — (\w+), line (\d+), span (\d+)", line)
        if not entry or not current_file:
            continue
        name, kind, lineno, _span = entry.group(1), entry.group(2), int(entry.group(3)), int(entry.group(4))
        source_lines = (ROOT / current_file).read_text(encoding="utf-8").splitlines()
        assert 1 <= lineno <= len(source_lines), f"{current_file}:{lineno} out of range for {name}"
        target = source_lines[lineno - 1]
        assert name in target, f"{current_file}:{lineno} does not define {name!r}: {target.strip()!r}"
        checked += 1

    assert checked > 100, f"index suspiciously small ({checked} symbols verified)"


def test_index_covers_the_files_that_drove_the_grep_cost():
    """The two files that dominated lookup cost must be indexed."""
    content = INDEX.read_text(encoding="utf-8")
    assert "`app/main.py`" in content
    assert "`shared-ui/app.js`" in content


def test_generator_is_idempotent():
    """Running twice must not change the output (no timestamps/ordering churn)."""
    first = INDEX.read_text(encoding="utf-8")
    subprocess.run([sys.executable, str(SCRIPT)], capture_output=True, text=True, cwd=ROOT, check=True)
    assert INDEX.read_text(encoding="utf-8") == first, "generator output is not stable"
