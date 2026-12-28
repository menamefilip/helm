"""Undo regression: reverse-apply must carry binary payloads (field bug 2026-12-28).

git apply -R fails with "cannot apply binary patch" when `git diff` omits
--binary; a working tree touching vendored Monaco assets hit exactly that.
"""
import subprocess

from app.git_tools import _undo_run_patch, _git_head_commit


def _git(repo, *args):
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    )


def _init_repo(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "config", "commit.gpgsign", "false")
    return repo


def test_undo_reverts_binary_and_text_changes(tmp_path):
    repo = _init_repo(tmp_path)
    binary = repo / "vendor" / "asset.bin"
    binary.parent.mkdir()
    original = b"\x00\x01\x02vendor-bytes"
    binary.write_bytes(original)
    text = repo / "a.txt"
    text.write_text("original text\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-m", "base")
    base = _git_head_commit(repo)
    assert base

    # working tree now diverges: binary + text both modified
    binary.write_bytes(b"\x00\x03\x04changed-bytes")
    text.write_text("changed text\n", encoding="utf-8")

    result = _undo_run_patch(repo, base)
    assert result["exit_code"] == 0, result
    assert binary.read_bytes() == original
    assert text.read_text(encoding="utf-8") == "original text\n"


def test_undo_without_changes_reports_failure_not_crash(tmp_path):
    repo = _init_repo(tmp_path)
    (repo / "a.txt").write_text("x", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-m", "base")
    base = _git_head_commit(repo)
    result = _undo_run_patch(repo, base)
    assert result["exit_code"] == 1  # "no diff to undo"
