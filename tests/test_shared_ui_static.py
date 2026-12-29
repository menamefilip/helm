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
    quest_start = css.index('.stage-view[data-view="tasks"] .quest-shell')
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
    assert "case 'tasks':" in js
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


def test_empty_chat_home_is_welcome_without_fake_conversation():
    html = INDEX.read_text(encoding="utf-8")
    js = APP_JS.read_text(encoding="utf-8")
    welcome = re.search(r'<div class="chat-welcome"([^>]*)>', html)
    chat_head = re.search(r'<div class="chat-head"([^>]*)>', html)
    thread = re.search(r'<div class="chat-thread"([^>]*)>', html)
    assert welcome and "data-chat-welcome" in welcome.group(1)
    assert chat_head and "hidden" in chat_head.group(1)
    assert thread and "hidden" in thread.group(1)
    assert "Čím ti dnes môžem pomôcť?" in html
    assert "Nechajme to takto a hore pridaj Chat." not in html + js
    assert "Vyber chat alebo napíš správu dole." not in js


def test_empty_existing_chat_welcome_copy_matches_selected_chat():
    js = APP_JS.read_text(encoding="utf-8")
    start = js.index("function renderChatWelcome(")
    end = js.index("function renderChatMessages", start)
    welcome_body = js[start:end]

    assert "activeChat" in welcome_body
    assert "pokračuj v tomto chate" in welcome_body


def test_first_prompt_creates_chat_when_no_chat_is_selected():
    js = APP_JS.read_text(encoding="utf-8")
    send_start = js.index("async function createMessageAndRun()")
    send_end = js.index("async function apiFetch", send_start)
    send_body = js[send_start:send_end]
    assert "async function createChatForPrompt" in js
    assert "const projectId = activeProject.id" in js
    assert "apiFetch(`/api/projects/${projectId}/chats`" in js
    assert "await createChatForPrompt(prompt)" in send_body
    assert "if (!activeChat) return;" not in send_body


def test_first_prompt_pins_mode_and_returns_created_chat_after_async_create():
    js = APP_JS.read_text(encoding="utf-8")
    helper_start = js.index("async function createChatForPrompt(")
    helper_end = js.index("\n  async function createNewChat", helper_start)
    helper = js[helper_start:helper_end]
    request_start = helper.index("await apiFetch")
    before_request = helper[:request_start]
    after_request = helper[request_start:]

    assert re.search(r"const (?:targetMode|projectMode|mode) = currentUiMode;", before_request)
    assert "hydrateState(targetMode, projectSlug, chat.id)" in after_request
    assert "return createdChat;" in after_request
    assert "return activeChat;" not in after_request


def test_mode_switch_is_ignored_while_first_chat_creation_is_pending():
    js = APP_JS.read_text(encoding="utf-8")
    mode_handler_start = js.index("document.querySelectorAll('.mode').forEach(btn => {", js.index("function init"))
    mode_handler_end = js.index("\n    });", mode_handler_start)
    mode_handler = js[mode_handler_start:mode_handler_end]

    assert "if (isCreatingChatForPrompt) return;" in mode_handler


def test_new_chat_hydration_skips_background_message_refresh():
    js = APP_JS.read_text(encoding="utf-8")
    hydrate_start = js.index("async function hydrateState(")
    hydrate_end = js.index("async function createChatForPrompt", hydrate_start)
    hydrate_body = js[hydrate_start:hydrate_end]
    select_start = js.index("function selectChat(")
    select_end = js.index("function updateChatHeader", select_start)
    select_body = js[select_start:select_end]

    assert "selectChat(nextChat, { skipMessages: true })" in hydrate_body
    assert "if (!skipMessages) refreshMessages().catch" in select_body


def test_message_refresh_discards_stale_responses_after_local_append():
    js = APP_JS.read_text(encoding="utf-8")
    refresh_start = js.index("async function refreshMessages(")
    refresh_end = js.index("function syncComposerAvailability", refresh_start)
    refresh_body = js[refresh_start:refresh_end]
    append_start = js.index("function appendLocalMessage(")
    append_end = js.index("function handleSlashCommand", append_start)
    append_body = js[append_start:append_end]

    assert "const requestId = ++messageRefreshRequestId;" in refresh_body
    assert "requestId !== messageRefreshRequestId" in refresh_body
    assert re.search(r"catch \(error\) \{[\s\S]*?requestId !== messageRefreshRequestId[\s\S]*?throw error;", refresh_body)
    assert "messageRefreshRequestId += 1;" in append_body


def test_latest_run_is_hydrated_into_active_run_for_runtime_polling():
    js = APP_JS.read_text(encoding="utf-8")
    refresh_start = js.index("async function refreshLatestRun(")
    refresh_end = js.index("function renderRunEvents", refresh_start)
    refresh_body = js[refresh_start:refresh_end]

    assert "activeRun = latest.run;" in refresh_body


def test_latest_run_ignores_event_errors_after_active_chat_changes():
    js = APP_JS.read_text(encoding="utf-8")
    refresh_start = js.index("async function refreshLatestRun(")
    refresh_end = js.index("function renderRunEvents", refresh_start)
    refresh_body = js[refresh_start:refresh_end]

    assert re.search(
        r"\} catch \(_\) \{\s*if \(!activeChat \|\| activeChat\.id !== chatId\) return null;\s*renderRunEvents\(\[\], latest\.run\);\s*\}",
        refresh_body,
    )


def test_created_chat_is_selected_if_followup_hydration_fails():
    js = APP_JS.read_text(encoding="utf-8")
    helper_start = js.index("async function createChatForPrompt(")
    helper_end = js.index("async function createNewChat", helper_start)
    helper = js[helper_start:helper_end]

    assert "const targetProject = activeProject;" in helper
    assert "if (!createdChat || createdChat.id !== chat.id)" in helper
    assert "selectCreatedChatLocally(targetProject, chat);" in helper
    assert "return chat;" in helper


def test_chat_creation_is_single_flight_and_locks_plus_chat_action():
    js = APP_JS.read_text(encoding="utf-8")
    create_start = js.index("async function createChatForPrompt(")
    create_end = js.index("async function createNewChat", create_start)
    create_body = js[create_start:create_end]
    new_chat_start = js.index("async function createNewChat(")
    new_chat_end = js.index("function openProjectModal", new_chat_start)
    new_chat_body = js[new_chat_start:new_chat_end]
    availability_start = js.index("function syncComposerAvailability(")
    availability_end = js.index("function renderChatWelcome", availability_start)
    availability_body = js[availability_start:availability_end]

    assert "|| isCreatingChatForPrompt) return null;" in create_body
    assert "|| isCreatingChatForPrompt) return;" in new_chat_body
    assert "newChatButton.disabled = isCreatingChatForPrompt;" in availability_body


# ── P3.20: persist mode + project across reloads ─────────────────────────

def test_mode_and_project_persistence_keys_are_written():
    """P3.20: choosing a mode or project must survive a reload.

    The boot path used to hardcode `setMode('sideprojekt')`, so the user lost
    their place on every refresh. Both selections now go to localStorage.
    """
    js = APP_JS.read_text(encoding="utf-8")

    assert "'helm.uiMode'" in js, "mode persistence key missing"
    assert "'helm.activeProjectSlug'" in js, "project persistence key missing"
    assert "localStorage.setItem(HELM_UI_MODE_KEY, mode)" in js
    assert "localStorage.setItem(HELM_ACTIVE_PROJECT_KEY" in js

    # Writes happen at the selection choke points, not scattered per caller.
    set_mode_start = js.index("function setMode(mode)")
    set_mode_body = js[set_mode_start:js.index("function renderProject(", set_mode_start)]
    assert "HELM_UI_MODE_KEY" in set_mode_body, "setMode does not persist the mode"

    select_start = js.index("function selectProject(project)")
    select_body = js[select_start:js.index("function selectChat(", select_start)]
    assert "HELM_ACTIVE_PROJECT_KEY" in select_body, "selectProject does not persist the project"


def test_boot_restores_saved_mode_and_project_with_validation():
    """P3.20: boot reads the saved values, validates the mode against the known
    set, and hands the slug to hydrateState as the preferred project."""
    js = APP_JS.read_text(encoding="utf-8")

    mode_start = js.index("function savedUiMode()")
    mode_body = js[mode_start:js.index("function savedProjectSlug()", mode_start)]
    assert "HELM_KNOWN_MODES.includes(stored)" in mode_body, "saved mode not validated against known modes"
    assert "return 'sideprojekt';" in mode_body, "no safe default when the stored mode is invalid/missing"

    boot_start = js.index("const bootMode = savedUiMode();")
    boot_end = js.index("hydrateWorkspaceTree()", boot_start)
    boot_body = js[boot_start:boot_end]
    assert "setMode(bootMode);" in boot_body, "boot still hardcodes setMode"
    assert "setMode('sideprojekt');" not in boot_body, "boot hardcodes the sideprojekt default again"
    assert "hydrateState(bootMode, bootProjectSlug)" in boot_body, "boot does not pass the saved project to hydration"
