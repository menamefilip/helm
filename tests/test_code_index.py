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

import re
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


def test_generator_is_idempotent(tmp_path):
    """Running twice must not change the output (no timestamps/ordering churn).

    Runs the generator against a COPY of the repo, never the repo itself. Writing
    to the real docs/CODE_INDEX.md from a test made the suite order-dependent: if
    the committed index happened to be stale (e.g. app/main.py was edited and not
    yet regenerated), this test silently rewrote it, so
    test_code_index_exists_and_is_current passed or failed depending on which ran
    first. Four tests failed that way on a full run while passing in isolation.
    """
    import shutil

    clone = tmp_path / "repo"
    clone.mkdir()
    for rel in ("app", "scripts", "shared-ui"):
        src = ROOT / rel
        if src.exists():
            shutil.copytree(src, clone / rel, dirs_exist_ok=True)
    (clone / "docs").mkdir(exist_ok=True)

    script = clone / "scripts" / "generate_code_index.py"
    index = clone / "docs" / "CODE_INDEX.md"

    subprocess.run([sys.executable, str(script)], capture_output=True, text=True,
                   cwd=clone, check=True)
    first = index.read_text(encoding="utf-8")
    subprocess.run([sys.executable, str(script)], capture_output=True, text=True,
                   cwd=clone, check=True)
    assert index.read_text(encoding="utf-8") == first, "generator output is not stable"


def test_no_test_writes_the_committed_index():
    """Guard the guard: a test that regenerates the real index hides staleness.

    `--check` exists precisely so staleness is a failure. A test that quietly
    fixes the file instead converts that signal into a race between tests.
    """
    body = Path(__file__).read_text(encoding="utf-8")
    # The only permitted invocation against the real repo is --check.
    for match in re.finditer(r"subprocess\.run\(\s*\[([^\]]*)\]", body):
        call = match.group(1)
        if "SCRIPT" not in call:
            continue
        assert '"--check"' in call, (
            "a test runs the index generator against the real repo without "
            f"--check, which would rewrite the committed index: {call.strip()}"
        )


# --- The index must stay fresh without anyone remembering ---------------------
#
# test_code_index_exists_and_is_current above catches staleness, but only if
# someone runs the suite. The pre-commit hook is what makes freshness automatic.
# These tests protect the mechanism itself: a hook that silently stops being
# wired up would let the index rot exactly like docs/FILE_INDEX.md did.

HOOK = ROOT / "scripts" / "hooks" / "pre-commit"
INSTALLER = ROOT / "scripts" / "install_hooks.sh"


def test_precommit_hook_is_version_controlled_and_executable():
    """The hook lives in the repo, not only in .git/hooks (which is never cloned)."""
    assert HOOK.exists(), "pre-commit hook missing -- index freshness is manual again"
    assert INSTALLER.exists(), "hook installer missing"
    assert HOOK.stat().st_mode & 0o111, f"{HOOK} is not executable"


def test_precommit_hook_regenerates_and_stages_the_index():
    """End-to-end: touching a source file must refresh the index in that commit.

    Runs in a throwaway clone so the real working tree is never touched.
    """
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        clone = Path(tmp) / "clone"
        subprocess.run(
            ["git", "clone", "--quiet", "--no-hardlinks", str(ROOT), str(clone)],
            check=True, capture_output=True,
        )
        # Carry over the not-yet-committed hook/runtime state under test.
        for rel in ("scripts/hooks/pre-commit", "scripts/install_hooks.sh",
                    "scripts/generate_code_index.py", "app/workspace.py"):
            src, dst = ROOT / rel, clone / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")

        run = lambda *a: subprocess.run(  # noqa: E731
            a, cwd=clone, check=True, capture_output=True, text=True
        )
        run("git", "config", "user.email", "test@example.invalid")
        run("git", "config", "user.name", "test")
        run("bash", "scripts/install_hooks.sh")
        run("git", "add", "-A")
        # --allow-empty: once the files copied above are themselves committed in
        # the source repo, the clone has nothing to stage and a plain commit
        # exits 1. The baseline only needs to exist, not to contain changes.
        run("git", "commit", "-q", "--allow-empty", "-m", "baseline")

        probe = clone / "app" / "zz_hook_test_module.py"
        probe.write_text(
            "\n".join(["def hook_test_symbol():", "    pass", ""] + ["# pad"] * 450),
            encoding="utf-8",
        )
        run("git", "add", "app/zz_hook_test_module.py")

        index = clone / "docs" / "CODE_INDEX.md"
        assert "hook_test_symbol" not in index.read_text(encoding="utf-8")

        run("git", "commit", "-q", "-m", "add module")

        assert "hook_test_symbol" in index.read_text(encoding="utf-8"), (
            "pre-commit hook did not refresh the index"
        )
        committed = subprocess.run(
            ["git", "show", "--name-only", "--format=", "HEAD"],
            cwd=clone, check=True, capture_output=True, text=True,
        ).stdout
        assert "docs/CODE_INDEX.md" in committed, (
            "index refreshed but not staged into the same commit"
        )
