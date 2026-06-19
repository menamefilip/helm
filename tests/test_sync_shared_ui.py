from pathlib import Path

import pytest

from scripts import sync_shared_ui


def test_sync_shared_ui_push_pull_and_check(tmp_path, monkeypatch, capsys):
    tracked = tmp_path / "tracked"
    live = tmp_path / "live"
    tracked.mkdir()
    live.mkdir()
    monkeypatch.setattr(sync_shared_ui, "TRACKED_ROOT", tracked)
    monkeypatch.setattr(sync_shared_ui, "LIVE_ROOT", live)

    for name in sync_shared_ui.SYNC_FILES:
        (tracked / name).write_text(f"tracked {name}", encoding="utf-8")

    sync_shared_ui.copy_files(tracked, live)
    sync_shared_ui.check_files()
    assert "OK: shared-ui files match" in capsys.readouterr().out

    for name in sync_shared_ui.SYNC_FILES:
        assert (live / name).read_text(encoding="utf-8") == f"tracked {name}"
        (live / name).write_text(f"live {name}", encoding="utf-8")

    with pytest.raises(SystemExit, match="DIFF: shared UI mismatch"):
        sync_shared_ui.check_files()

    sync_shared_ui.copy_files(live, tracked)
    sync_shared_ui.check_files()
    for name in sync_shared_ui.SYNC_FILES:
        assert (tracked / name).read_text(encoding="utf-8") == f"live {name}"


def test_sync_shared_ui_missing_source_fails(tmp_path, monkeypatch):
    tracked = tmp_path / "tracked"
    live = tmp_path / "live"
    tracked.mkdir()
    live.mkdir()
    monkeypatch.setattr(sync_shared_ui, "TRACKED_ROOT", tracked)
    monkeypatch.setattr(sync_shared_ui, "LIVE_ROOT", live)

    with pytest.raises(SystemExit, match="Missing source UI file"):
        sync_shared_ui.copy_files(tracked, live)
