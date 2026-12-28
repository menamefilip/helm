# Helm Shared UI Index

First-stop map of the shared browser UI. The runtime agent's retrieval
feeds this file into input.md — keep it TRUE: only symbols that exist in
`shared-ui/ui/*.js` RIGHT NOW. (2026-12-28: an earlier version pointed at
the generated app.js bundle and at 6 functions deleted in M26, which is
why the field run spent 26 calls listing directories hunting for owners
that do not exist. `test_ui_index_truth` fails if any symbol below dies
again.)

## Structure

- `shared-ui/index.html` — HTML shell: layout, panel markup, status bar,
  script/style includes. Served directly (never generated).
- `shared-ui/styles.css` — all visual system. Section comments in caps,
  e.g. `PRAVÝ PANEL — Agent Console`.
- `shared-ui/ui/*.js` — the SOURCE modules, edit these only.
- `shared-ui/app.js` — GENERATED concatenation of `ui/*.js` in
  `UI_MODULE_ORDER` (`scripts/build_app_js.py`). Never edit by hand;
  rebuild after any ui/*.js change. Line numbers match no real file.

Module map (`ui/*.js`, order = build order):

| file | owns |
|---|---|
| `state.js` | shared variables, CHAT_COMMANDS, console state |
| `projects.js` | project list/cards, workspace files |
| `everyday.js` | Telegram sync panel |
| `workspace.js` | project workspace panels |
| `chat.js` | chat rendering, runtime polling (`startRuntimePolling`) |
| `console.js` | Agent Console: `refreshLatestRun`, `renderRunEvents`, `renderHeaderStatus`, `renderToolbox`, `renderProgressPanel`, `applyConsoleMode`, `applyConsoleActivityTab` |
| `events.js` | SSE wiring, browser notifications |
| `composer.js` | input bar, `apiFetch`, `createMessageAndRun` |
| `view.js` | workspace tabs: `setWorkspaceView`, live progress poll (`startLiveProgressPolling`), folder tree |
| `tree.js` | sidebar folder tree paging/scroll |
| `fileviewer.js` | file peek view |
| `settings.js` | settings modal, themes |
| `boot.js` | hydration (`hydrateState`), SSE connect, boot wiring |

## Where to edit (by surface)

- Agent Console header/strip: markup `index.html` search `data-agent-console`;
  logic `ui/console.js` search `renderHeaderStatus`; styles search `PRAVÝ PANEL`.
- Activity tabs (tools/actions/terminal/thinking/diff): `ui/console.js` search
  `applyConsoleActivityTab`; DOM contracts `data-console-activity-tab`,
  `data-activity-feed`, `data-terminal-output`.
- Workspace panels (tasks/map/chat): markup `index.html` search
  `data-view=`; whitelist + switch in `ui/view.js` search `setWorkspaceView`;
  status-bar buttons `index.html` search `data-workspace-tab`.
- Composer/input: `ui/composer.js`; it lives INSIDE the chat stage-view.
- Terminal/shell dock: `ui/console.js` search `refreshTerminalOutput`;
  toggle `data-shell-toggle` in `index.html`.
- API calls: `ui/composer.js` `apiFetch` is the single fetch wrapper.

## After UI edits

1. `python3 scripts/build_app_js.py && node --check shared-ui/app.js`
2. `python3 scripts/sync_shared_ui.py`
3. Browser smoke on `http://127.0.0.1:8791/` (Dev) — hard-refresh after.

## Token discipline

Never read all UI files: grep the symbol here first, then a bounded
`read_file` chunk in the owning module. Never open `shared-ui/app.js` —
it is generated; its line numbers correspond to nothing on disk.
