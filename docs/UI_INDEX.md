# Helm Shared UI Index

Generated after the shared UI split. Use this as the first-stop map before opening UI files.

## Files

- `shared-ui/index.html` — HTML shell only (~300 lines). Layout markup, panel structure, settings modal, script/style includes.
- `shared-ui/styles.css` — visual system and layout styles. Search section comments like `PRAVÝ PANEL — Agent Console`.
- `shared-ui/app.js` — all browser behavior/API calls/rendering helpers.
- Live synced target: `~/ObsidianVault/Bob-File-Share/`.
- Sync helper: `python scripts/sync_shared_ui.py --check` / `python scripts/sync_shared_ui.py`.

## Where to edit

### Agent Console UI

- Markup: `shared-ui/index.html`, search `data-agent-console`.
- Styles: `shared-ui/styles.css`, search `PRAVÝ PANEL — Agent Console`, `.console-mode-toggle`, `.thinking-feed`, `.activity-row`.
- Logic: `shared-ui/app.js`, search:
  - `renderRunEvents`
  - `applyConsoleMode`
  - `renderThinkingPanel`
  - `renderConsoleTask`
  - `renderToolbox`
  - `eventTitle`
  - `payloadDetail`
  - `isToolishEvent`

### Workspace tabs / central panels

- Markup: `shared-ui/index.html`, search `data-workspace-tab`, `data-view="quest"`, `data-view="map"`, `data-view="chat"`.
- Logic: `shared-ui/app.js`, search `setWorkspaceView`.
- Styles: `shared-ui/styles.css`, search `.workspace-tabs`, `.stage-view`, `.project-workspace`.

### API calls

In `shared-ui/app.js`, search:

- `apiFetch`
- `hydrateState`
- `refreshLatestRun`
- `createMessageAndRun`
- `runBobRuntime`
- `refreshContextPacket`
- `refreshTelegramSyncPanel`

### Settings / theme

- Markup: `shared-ui/index.html`, search `data-settings-overlay`, `data-theme-select`.
- Logic: `shared-ui/app.js`, search `refreshSettings`, `updateTheme`, `applyTheme`.
- Styles: `shared-ui/styles.css`, search `.settings-overlay`, `[data-theme=`.

## Token discipline

- Never read all UI files unless explicitly needed.
- Use `search_files` for the symbols above, then bounded `read_file` chunks.
- Prefer browser DOM assertions for behavior verification.
- After UI edits:
  1. `node --check shared-ui/app.js`
  2. `python scripts/sync_shared_ui.py`
  3. `python scripts/sync_shared_ui.py --check`
  4. browser smoke on `http://127.0.0.1:8790/?consoleDemo`
