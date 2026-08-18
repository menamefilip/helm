from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP_JS = ROOT / "shared-ui" / "app.js"
STYLES = ROOT / "shared-ui" / "styles.css"


def test_quest_tab_uses_theme_variables_for_shell_and_rows():
    css = STYLES.read_text(encoding="utf-8")
    quest_start = css.index('.stage-view[data-view="quest"] .quest-shell')
    quest_css = css[quest_start:]

    assert "--quest-bg" in css
    assert "--quest-border" in css
    assert "--quest-accent" in css
    assert "--quest-text" in css
    assert "border: 1px solid var(--quest-border)" in quest_css
    assert "background: var(--quest-bg)" in quest_css
    assert "color: var(--quest-text)" in quest_css
    assert "box-shadow: inset 0 0 0 1px" in quest_css


def test_chat_slash_commands_are_handled_client_side_before_runtime():
    js = APP_JS.read_text(encoding="utf-8")

    assert "const CHAT_COMMANDS" in js
    assert "function handleSlashCommand" in js
    assert "case 'clear':" in js
    assert "case 'help':" in js
    assert "case 'quest':" in js
    assert "case 'map':" in js
    assert "case 'chat':" in js
    assert "case 'theme':" in js
    assert "if (handleSlashCommand(prompt))" in js


# ── M16: coding-tool UI contracts ────────────────────────────────────────

INDEX = ROOT / "shared-ui" / "index.html"


def test_agent_console_has_live_progress_and_diff_panels():
    html = INDEX.read_text(encoding="utf-8")
    assert "data-live-progress-panel" in html
    assert "data-live-progress-box" in html
    assert "data-live-progress-badge" in html
    assert "data-diff-panel" in html
    assert "data-diff-files" in html
    assert "data-refresh-diff" in html


def test_map_tab_has_real_file_tree_shell():
    html = INDEX.read_text(encoding="utf-8")
    assert "data-file-tree-shell" in html
    assert "data-file-tree-body" in html
    assert "data-file-tree-refresh" in html


def test_app_js_wires_live_progress_diff_and_tree():
    js = APP_JS.read_text(encoding="utf-8")
    assert "function renderLiveProgress" in js
    assert "function startLiveProgressPolling" in js
    assert "function stopLiveProgressPolling" in js
    assert "async function refreshDiff" in js
    assert "async function refreshFileTree" in js
    assert "/live`" in js
    assert "/diff`" in js
    assert "/api/workspace/tree?" in js
    # polling must stop on terminal states to avoid runaway intervals
    assert "if (status !== 'running' && status !== 'queued') stopLiveProgressPolling();" in js


def test_m16_panels_have_styles():
    css = STYLES.read_text(encoding="utf-8")
    assert ".live-progress-box" in css
    assert ".diff-row" in css
    assert ".file-tree-shell" in css
    assert ".file-tree-row" in css


def test_tier_badge_present_in_ui():
    html = (ROOT / "shared-ui" / "index.html").read_text(encoding="utf-8")
    assert "data-tier-badge" in html


def test_tier_badge_styled():
    css = STYLES.read_text(encoding="utf-8")
    assert ".tier-badge" in css
    assert ".tier-badge.is-manual" in css


def test_tier_preview_and_override_wired():
    js = APP_JS.read_text(encoding="utf-8")
    assert "/api/context/classify" in js
    assert "scheduleTierPreview" in js
    assert "consumeTierOverride" in js
    assert "runBody.context_tier" in js
