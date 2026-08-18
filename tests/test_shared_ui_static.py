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
