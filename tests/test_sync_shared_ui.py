from pathlib import Path

import pytest

from scripts import sync_shared_ui


def test_sync_shared_ui_push_pull_and_check(tmp_path, monkeypatch, capsys):
    tracked = tmp_path / "tracked"
    live = tmp_path / "live"
    tracked.mkdir()
    live.mkdir()
    monkeypatch.setattr(sync_shared_ui, "TRACKED_ROOT", tracked)
    monkeypatch.setattr(sync_shared_ui, "MIRROR_ROOT", live)

    assert "assets/helm-logo.png" in sync_shared_ui.SYNC_FILES
    for name in sync_shared_ui.SYNC_FILES:
        source = tracked / name
        source.parent.mkdir(parents=True, exist_ok=True)
        if name.endswith(".png"):
            source.write_bytes(b"png-fixture")
        else:
            source.write_text(f"tracked {name}", encoding="utf-8")

    sync_shared_ui.copy_files(tracked, live)
    sync_shared_ui.check_files()
    assert "OK: shared UI files match" in capsys.readouterr().out

    for name in sync_shared_ui.SYNC_FILES:
        live_file = live / name
        tracked_file = tracked / name
        if name.endswith(".png"):
            assert live_file.read_bytes() == tracked_file.read_bytes()
            live_file.write_bytes(b"png-changed")
        else:
            assert live_file.read_text(encoding="utf-8") == f"tracked {name}"
            live_file.write_text(f"live {name}", encoding="utf-8")

    with pytest.raises(SystemExit, match="DIFF: shared UI mismatch"):
        sync_shared_ui.check_files()

    sync_shared_ui.copy_files(live, tracked)
    sync_shared_ui.check_files()
    for name in sync_shared_ui.SYNC_FILES:
        if name.endswith(".png"):
            assert (tracked / name).read_bytes() == (live / name).read_bytes()
        else:
            assert (tracked / name).read_text(encoding="utf-8") == f"live {name}"


def test_sync_shared_ui_missing_source_fails(tmp_path, monkeypatch):
    tracked = tmp_path / "tracked"
    live = tmp_path / "live"
    tracked.mkdir()
    live.mkdir()
    monkeypatch.setattr(sync_shared_ui, "TRACKED_ROOT", tracked)
    monkeypatch.setattr(sync_shared_ui, "MIRROR_ROOT", live)

    with pytest.raises(SystemExit, match="Missing source UI file"):
        sync_shared_ui.copy_files(tracked, live)


def test_chat_renderer_does_not_limit_history_to_last_four_messages():
    app_js = (Path(__file__).resolve().parents[1] / "shared-ui" / "app.js").read_text(encoding="utf-8")
    render_start = app_js.index("function renderChatMessages")
    render_end = app_js.index("function scrollChatThreadAfterRender", render_start)
    render_body = app_js[render_start:render_end]

    assert ".slice(-4)" not in render_body
    assert ".map(message => renderMessageBubble(message))" in render_body
