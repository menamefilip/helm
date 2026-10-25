import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP_JS = ROOT / "shared-ui" / "app.js"
STYLES = ROOT / "shared-ui" / "styles.css"
INDEX = ROOT / "shared-ui" / "index.html"


def test_sidebar_folder_tree_is_live_not_hardcoded():
    """The Open folder tree must be rendered from the API, not baked into HTML.

    M21: index.html shipped a hardcoded placeholder listing (app/main.py, db.py,
    Bob-File-Share/index.html, tests, scripts) that never reflected the real
    workspace. Filip asked for the selected folder to actually expand, which is
    impossible while the markup is static.
    """
    html = INDEX.read_text(encoding="utf-8")
    tree_start = html.index("data-folder-tree")
    tree_block = html[tree_start:tree_start + 400]

    assert "main.py" not in tree_block, "hardcoded placeholder entries still in folder tree markup"
    assert "Bob-File-Share" not in tree_block, "hardcoded placeholder entries still in folder tree markup"


def test_sidebar_folder_tree_renders_and_expands_from_api():
    js = APP_JS.read_text(encoding="utf-8")

    assert "renderFolderTree" in js, "no renderer for the sidebar folder tree"
    assert "data-folder-tree" in js, "renderer never targets the sidebar tree container"
    # Selecting a folder must expand it, not merely highlight it.
    assert "expandedFolders" in js, "no expanded-folder state, so selection cannot auto-expand"


def test_duplicate_map_tab_tree_removed():
    """MAP tab tree was a duplicate of the sidebar tree; Filip asked to remove it.

    Both rendered the same `/api/workspace/tree` data, so the MAP copy was pure
    duplication once the sidebar tree became live. The real markup hook is
    `data-file-tree-shell` (an earlier version of this test asserted on a
    non-existent `data-map-tree` and therefore passed vacuously).
    """
    html = INDEX.read_text(encoding="utf-8")
    assert "data-file-tree-shell" not in html, "duplicate MAP tab file tree still present"
    js = APP_JS.read_text(encoding="utf-8")
    assert "data-file-tree-body" not in js, "MAP tab tree renderer still wired up"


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


def test_agent_console_has_progress_and_diff_tabs():
    html = INDEX.read_text(encoding="utf-8")
    assert "data-progress-panel" in html
    assert "data-progress-box" in html
    assert "data-progress-badge" in html
    assert "data-stage-progress" in html
    # Diff is now a toolbox tab, not a standalone panel
    assert "data-console-activity-tab=\"diff\"" in html
    assert "data-thinking-tab-count" in html


def test_map_tab_has_no_duplicate_file_tree():
    """M21 replaced this: the MAP tab's tree duplicated the sidebar tree.

    Was `test_map_tab_has_real_file_tree_shell`, asserting the M16 MAP-tab tree
    exists. Filip asked for it to be removed once the sidebar tree became live,
    since both rendered the same /api/workspace/tree data. The MAP tab keeps its
    mind-map preview.
    """
    html = INDEX.read_text(encoding="utf-8")
    assert "data-file-tree-shell" not in html
    assert "data-file-tree-body" not in html
    assert "data-map-preview" in html, "MAP tab lost its mind-map preview"


def test_app_js_wires_progress_diff_and_tree():
    js = APP_JS.read_text(encoding="utf-8")
    assert "function renderProgressPanel" in js
    assert "function renderHeaderStatus" in js
    assert "function startLiveProgressPolling" in js
    assert "function stopLiveProgressPolling" in js
    assert "async function refreshDiffOutput" in js
    # M21: refreshFileTree (MAP tab) became renderFolderTree (sidebar).
    assert "async function renderFolderTree" in js
    assert "/diff`" in js
    assert "/api/workspace/tree?" in js
    # polling must stop on terminal states to avoid runaway intervals
    assert "stopLiveProgressPolling();" in js

def test_m16_panels_have_styles():
    css = STYLES.read_text(encoding="utf-8")
    assert ".progress-box" in css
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


def test_workspace_path_is_truncated_within_topbar():
    css = STYLES.read_text(encoding="utf-8")
    project_rule = re.search(r"\.topbar-project\s*\{([^}]*)\}", css, re.S)
    path_rule = re.search(r"\.topbar-project\s+\[data-active-project-path\]\s*\{([^}]*)\}", css, re.S)
    assert project_rule, "topbar project column must have an explicit shrink rule"
    assert "min-width: 0" in project_rule.group(1)
    assert path_rule, "active workspace path needs a bounded overflow rule"
    for declaration in ("max-width: 100%", "overflow: hidden", "text-overflow: ellipsis", "white-space: nowrap"):
        assert declaration in path_rule.group(1)


def test_composer_shrinks_to_main_panel_without_clipping_send_button():
    css = STYLES.read_text(encoding="utf-8")
    composer_rule = re.search(r"\.composer\s*\{([^}]*)\}", css, re.S)
    input_rule = re.search(r"\.input-bar\s*\{([^}]*)\}", css, re.S)
    assert composer_rule and "min-width: 0" in composer_rule.group(1)
    assert "width: 100%" in composer_rule.group(1)
    assert input_rule and "min-width: 0" in input_rule.group(1)
    assert "width: 100%" in input_rule.group(1)


def test_main_panel_grid_track_can_shrink_to_available_width():
    css = STYLES.read_text(encoding="utf-8")
    main_rule = re.search(r"\.main\s*\{([^}]*)\}", css, re.S)
    assert main_rule and "min-width: 0" in main_rule.group(1)
    assert "grid-template-columns: minmax(0, 1fr)" in main_rule.group(1)


def test_narrow_topbar_allows_project_column_to_shrink_for_controls():
    css = STYLES.read_text(encoding="utf-8")
    media = css.split("@media (max-width: 1380px)", 1)[1].split("@media (max-width: 1240px)", 1)[0]
    assert "grid-template-columns: minmax(0, 1fr) auto auto" in media
    assert "grid-template-columns: minmax(220px, 1fr) auto auto" not in media
