# Helm Shared UI Index

Generated after the shared UI split. Use this as the first-stop map before opening UI files.

## M16 coding-tool panels (2026-08-18)

Agent Console (`shared-ui/index.html`):

- `[data-live-progress-panel]` / `[data-live-progress-box]` / `[data-live-progress-badge]`
  — streaming run progress; badge gets `.is-running` while polling.
- `[data-diff-panel]` / `[data-diff-files]` / `[data-diff-patch]` / `[data-refresh-diff]`
  — repo diff; `.diff-scope-note` renders the "repo" badge so scope is not misread.

MAP tab:

- `[data-file-tree-shell]` / `[data-file-tree-body]` / `[data-file-tree-path]` /
  `[data-file-tree-refresh]` — real CODEBASE tree.

`shared-ui/app.js` owners: `renderLiveProgress`, `startLiveProgressPolling`,
`stopLiveProgressPolling`, `refreshDiff`, `refreshFileTree`.

Layout pitfall: the file tree shell needs `flex: 1 1 55%` + `min-height`, and
`.map-preview` must not keep `min-height: 360px`, or the tree collapses to 0 height
inside the flex-column stage view.

## Files

- `shared-ui/index.html` — HTML shell only (~300 lines). Layout markup, panel structure, settings modal, script/style includes.
- `shared-ui/styles.css` — visual system and layout styles. Search section comments like `PRAVÝ PANEL — Agent Console`.
- `shared-ui/app.js` — all browser behavior/API calls/rendering helpers.
- Live synced target: `~/ObsidianVault/Bob-File-Share/`.
- Sync helper: `python scripts/sync_shared_ui.py --check` / `python scripts/sync_shared_ui.py`.

## Where to edit

### Agent Console UI

- Markup: `shared-ui/index.html`, search `data-agent-console`.
- Styles: `shared-ui/styles.css`, search `PRAVÝ PANEL — Agent Console`, `.console-mode-toggle`, `.activity-tabs`, `.activity-row`, `.running-pulse`, `.thinking-feed`.
- DOM contracts: `data-console-activity-tab="tools|actions"`, `data-close-activity-detail`, `data-tools-tab-count`, `data-actions-tab-count`, `data-activity-title`.
- Logic: `shared-ui/app.js`, search:
  - `renderRunEvents`
  - `applyConsoleMode`
  - `applyConsoleActivityTab`
  - `setConsoleActivityTab`
  - `closeActivityDetail`
  - `renderThinkingPanel`
  - `renderConsoleTask`
  - `renderTeamWorkflowPanel`
  - `renderTeamStep`
  - `createTeamWorkflowTemplate`
  - `updateTeamStepStatus`
  - `renderToolbox`
  - `eventTitle`
  - `payloadDetail`
  - `isToolishEvent`
  - `isToolCallEvent`
  - `isActionishEvent`

### TEAM Workflow panel

- Markup: `shared-ui/index.html`, search `data-team-workflow-panel`, `data-team-workflow-body`, `data-team-workflow-count`.
- Styles: `shared-ui/styles.css`, search `.team-workflow-card`, `.team-step`, `.team-step-actions`, `.console-expert-strip`, `.team-agent-*`.
- Logic: `shared-ui/app.js`, search `renderTeamWorkflowPanel`, `renderTeamStep`, `createTeamWorkflowTemplate`, `updateTeamStepStatus`, `team_agent_task_updated`, `eventTitle`, `payloadDetail`.
- API calls: `GET /api/projects/{project_id}/team-workflows?status=all`, `POST /api/runs/{run_id}/team-workflow-template`, `PATCH /api/team-workflows/{workflow_id}/steps/{step_id}`.
- M14c bridge fields: `agent_goal`, `agent_status`, `self_report`, `verified_evidence`. UI shows bridge status/goal and compact self-report/evidence indicators; manual status controls sync fake `agent_status` (`active→running`, `done→done`, `blocked→failed`).
- Safety invariant: TEAM panel may show/update workflow status, but verifier evidence remains separate from executor/reviewer self-report. Generic workflow events should avoid raw long report/evidence bodies.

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
