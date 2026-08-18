# API_INDEX

Generated: 2026-06-27 20:11:58
Project: HELM

## Backend Routes Detected

- `GET /` — defined in `app/main.py`
- `GET /styles.css` — defined in `app/main.py`
- `GET /app.js` — defined in `app/main.py`
- `GET /health` — defined in `app/main.py`
- `GET /api/state` — defined in `app/main.py`
- `GET /api/settings` — defined in `app/main.py`
- `PATCH /api/settings` — defined in `app/main.py`
- `GET /api/chats/{chat_id}/context-meter` — defined in `app/main.py`
- `GET /api/chats/{chat_id}/context-packet` — defined in `app/main.py`
- `GET /api/goals/visions` — defined in `app/main.py`
- `POST /api/goals/visions` — defined in `app/main.py`
- `PATCH /api/goals/visions/{vision_id}` — defined in `app/main.py`
- `GET /api/daily-plan/{date}` — defined in `app/main.py`
- `PUT /api/daily-plan/{date}` — defined in `app/main.py`
- `POST /api/daily-plan/{date}/items` — defined in `app/main.py`
- `PATCH /api/daily-plan/items/{item_id}` — defined in `app/main.py`
- `GET /api/everyday` — defined in `app/main.py`
- `POST /api/everyday/items` — defined in `app/main.py`
- `PATCH /api/everyday/items/{item_id}` — defined in `app/main.py`
- `GET /api/memory` — defined in `app/main.py`
- `POST /api/memory` — defined in `app/main.py`
- `PATCH /api/memory/{memory_id}` — defined in `app/main.py`
- `GET /api/telegram/sync` — defined in `app/main.py`
- `PATCH /api/telegram/sync/settings` — defined in `app/main.py`
- `GET /api/telegram/inbox` — defined in `app/main.py`
- `POST /api/telegram/inbox` — defined in `app/main.py`
- `PATCH /api/telegram/inbox/{inbox_id}` — defined in `app/main.py`
- `POST /api/telegram/inbox/{inbox_id}/capture` — defined in `app/main.py`
- `GET /api/telegram/outbox` — defined in `app/main.py`
- `POST /api/telegram/outbox` — defined in `app/main.py`
- `PATCH /api/telegram/outbox/{outbox_id}` — defined in `app/main.py`
- `POST /api/projects` — defined in `app/main.py`
- `POST /api/projects/{project_id}/chats` — defined in `app/main.py`
- `GET /api/projects/{project_id}/workspace` — defined in `app/main.py`
- `PUT /api/projects/{project_id}/context` — defined in `app/main.py`
- `POST /api/projects/{project_id}/goals` — defined in `app/main.py`
- `PATCH /api/projects/{project_id}/goals/{goal_id}` — defined in `app/main.py`
- `POST /api/projects/{project_id}/tasks` — defined in `app/main.py`
- `PATCH /api/projects/{project_id}/tasks/{task_id}` — defined in `app/main.py`
- `GET /api/projects/{project_id}/team-workflows` — defined in `app/main.py`
- `POST /api/projects/{project_id}/team-workflows` — defined in `app/main.py`
- `POST /api/runs/{run_id}/team-workflow-template` — defined in `app/main.py`
- `POST /api/team-workflows/{workflow_id}/steps` — defined in `app/main.py`
- `PATCH /api/team-workflows/{workflow_id}/steps/{step_id}` — defined in `app/main.py`
- `POST /api/projects/{project_id}/notes` — defined in `app/main.py`
- `POST /api/projects/{project_id}/files` — defined in `app/main.py`
- `PUT /api/projects/{project_id}/stage-defaults/{stage}` — defined in `app/main.py`
- `GET /api/workspace/tree` — defined in `app/main.py`
- `GET /api/chats/{chat_id}/messages` — defined in `app/main.py`
- `POST /api/chats/{chat_id}/messages` — defined in `app/main.py`
- `POST /api/chats/{chat_id}/runs` — defined in `app/main.py`
- `POST /api/chats/{chat_id}/run-loop` — defined in `app/main.py`
- `GET /api/chats/{chat_id}/runs/latest` — defined in `app/main.py`
- `GET /api/runs/{run_id}/events` — defined in `app/main.py`
- `POST /api/runs/{run_id}/telegram-report` — defined in `app/main.py`
- `GET /api/runs/{run_id}/stages` — defined in `app/main.py`
- `POST /api/runs/{run_id}/advance-stage` — defined in `app/main.py`
- `GET /api/runs/{run_id}/artifacts` — defined in `app/main.py`
- `GET /api/runs/{run_id}/artifact-versions/{artifact_name:path}` — defined in `app/main.py`
- `GET /api/runs/{run_id}/artifacts/{artifact_name:path}` — defined in `app/main.py`
- `PUT /api/runs/{run_id}/artifacts/{artifact_name:path}` — defined in `app/main.py`
- `POST /api/runs/{run_id}/approve` — defined in `app/main.py`
- `POST /api/runs/{run_id}/rerun-stage` — defined in `app/main.py`
- `POST /api/runs/{run_id}/runtime/start` — defined in `app/main.py`

## Frontend/API Calls Detected

- `/api/chats/{chat_id}/context-meter` — called from `app/main.py`
- `/api/chats/{chat_id}/context-packet` — called from `app/main.py`
- `/api/chats/{chat_id}/messages` — called from `app/main.py`
- `/api/chats/{chat_id}/run-loop` — called from `app/main.py`
- `/api/chats/{chat_id}/runs` — called from `app/main.py`
- `/api/chats/{chat_id}/runs/latest` — called from `app/main.py`
- `/api/daily-plan/items/{item_id}` — called from `app/main.py`
- `/api/daily-plan/{date}` — called from `app/main.py`
- `/api/daily-plan/{date}/items` — called from `app/main.py`
- `/api/everyday` — called from `app/main.py`
- `/api/everyday/items` — called from `app/main.py`
- `/api/everyday/items/{item_id}` — called from `app/main.py`
- `/api/goals/visions` — called from `app/main.py`
- `/api/goals/visions/{vision_id}` — called from `app/main.py`
- `/api/memory` — called from `app/main.py`
- `/api/memory/{memory_id}` — called from `app/main.py`
- `/api/projects` — called from `app/main.py`
- `/api/projects/{project_id}/chats` — called from `app/main.py`
- `/api/projects/{project_id}/context` — called from `app/main.py`
- `/api/projects/{project_id}/files` — called from `app/main.py`
- `/api/projects/{project_id}/goals` — called from `app/main.py`
- `/api/projects/{project_id}/goals/{goal_id}` — called from `app/main.py`
- `/api/projects/{project_id}/notes` — called from `app/main.py`
- `/api/projects/{project_id}/stage-defaults/{stage}` — called from `app/main.py`
- `/api/projects/{project_id}/tasks` — called from `app/main.py`
- `/api/projects/{project_id}/tasks/{task_id}` — called from `app/main.py`
- `/api/projects/{project_id}/team-workflows` — called from `app/main.py`
- `/api/projects/{project_id}/workspace` — called from `app/main.py`
- `/api/runs/{run_id}/advance-stage` — called from `app/main.py`
- `/api/runs/{run_id}/approve` — called from `app/main.py`
- `/api/runs/{run_id}/artifact-versions/{artifact_name:path}` — called from `app/main.py`
- `/api/runs/{run_id}/artifacts` — called from `app/main.py`
- `/api/runs/{run_id}/artifacts/{artifact_name:path}` — called from `app/main.py`
- `/api/runs/{run_id}/events` — called from `app/main.py`
- `/api/runs/{run_id}/rerun-stage` — called from `app/main.py`
- `/api/runs/{run_id}/runtime/start` — called from `app/main.py`
- `/api/runs/{run_id}/stages` — called from `app/main.py`
- `/api/runs/{run_id}/team-workflow-template` — called from `app/main.py`
- `/api/runs/{run_id}/telegram-report` — called from `app/main.py`
- `/api/settings` — called from `app/main.py`
- `/api/state` — called from `app/main.py`
- `/api/team-workflows/{workflow_id}/steps` — called from `app/main.py`
- `/api/team-workflows/{workflow_id}/steps/{step_id}` — called from `app/main.py`
- `/api/telegram/inbox` — called from `app/main.py`
- `/api/telegram/inbox/{inbox_id}` — called from `app/main.py`
- `/api/telegram/inbox/{inbox_id}/capture` — called from `app/main.py`
- `/api/telegram/outbox` — called from `app/main.py`
- `/api/telegram/outbox/{outbox_id}` — called from `app/main.py`
- `/api/telegram/sync` — called from `app/main.py`
- `/api/telegram/sync/settings` — called from `app/main.py`
- `/api/workspace/tree` — called from `app/main.py`
- `/api/projects` — called from `shared-ui/app.js`
- `/api/settings` — called from `shared-ui/app.js`
- `/api/telegram/inbox` — called from `shared-ui/app.js`
- `/api/telegram/sync` — called from `shared-ui/app.js`
- `/api/workspace/tree` — called from `shared-ui/app.js`
- `/api/approvals` — called from `tests/test_api.py`
- `/api/chats/999999/context-packet` — called from `tests/test_api.py`
- `/api/chats/{chat_id}/context-meter` — called from `tests/test_api.py`
- `/api/chats/{chat_id}/context-packet` — called from `tests/test_api.py`
- `/api/chats/{chat_id}/messages` — called from `tests/test_api.py`
- `/api/chats/{chat_id}/run-loop` — called from `tests/test_api.py`
- `/api/chats/{chat_id}/runs` — called from `tests/test_api.py`
- `/api/chats/{chat_id}/runs/latest` — called from `tests/test_api.py`
- `/api/daily-plan/2026-06-06` — called from `tests/test_api.py`
- `/api/daily-plan/2026-06-06/items` — called from `tests/test_api.py`
- `/api/daily-plan/2026-06-07` — called from `tests/test_api.py`
- `/api/daily-plan/2026-06-07/items` — called from `tests/test_api.py`
- `/api/daily-plan/2026-99-99` — called from `tests/test_api.py`
- `/api/everyday` — called from `tests/test_api.py`
- `/api/everyday/items` — called from `tests/test_api.py`
- `/api/everyday/items/9999` — called from `tests/test_api.py`
- `/api/goals/visions` — called from `tests/test_api.py`
- `/api/memory` — called from `tests/test_api.py`
- `/api/projects` — called from `tests/test_api.py`
- `/api/projects/{project_id}/team-workflows` — called from `tests/test_api.py`
- `/api/runs/{run_id}/stages` — called from `tests/test_api.py`
- `/api/settings` — called from `tests/test_api.py`
- `/api/state` — called from `tests/test_api.py`
- `/api/state?mode=sideproject` — called from `tests/test_api.py`
- `/api/telegram/inbox` — called from `tests/test_api.py`
- `/api/telegram/outbox` — called from `tests/test_api.py`
- `/api/telegram/sync` — called from `tests/test_api.py`
- `/api/telegram/sync/settings` — called from `tests/test_api.py`
- `/api/tutor/classify` — called from `tests/test_api.py`
- `/api/workspace/tree` — called from `tests/test_api.py`


## M16 Coding-Tool Endpoints

- `GET /api/runs/{run_id}/live` — streaming progress: `status`, `current_stage`,
  `waiting_for_tokens`, `stdout_tail` (last ~8KB of `runtime-stdout.log`, falls back to
  `output.md`), `tool_count`, `tools_recent` (last 12, secret-scrubbed summaries).
  Triggers runtime-event ingest + tool harvest. 404 for unknown run.
- `GET /api/runs/{run_id}/diff` — `git diff HEAD` for the Helm dev repo. Returns
  `scope: "repo_working_tree"`, `available`, `files[{path,added,removed}]`,
  `patch` (40KB cap), `truncated`. **Repo-wide, not run-isolated** — `run_id` is contextual.
- `GET /api/workspace/tree?path=&depth=` — bounded listing. `depth` clamped 1-4,
  max 400 entries, skips `.git`/`node_modules`/`snapshots`/dotfiles, symlink-cycle guarded.
  `400` when `path` escapes the workspace root. Returns `root`, `path`, `relative_path`,
  `depth`, `entries[{name,path,type,depth,size}]`; legacy `items` key retained.

Invariants:

- `tool_activity` events harvested from the runtime state DB carry
  `source: "runtime_state_db"` plus `external_message_id` for idempotency.
- Concurrent polling of `/events` and `/live` must not duplicate tool events.

## Semantic Notes / Current Contracts

- TEAM workflow routes: `GET/POST /api/projects/{project_id}/team-workflows`, `POST /api/runs/{run_id}/team-workflow-template`, `POST /api/team-workflows/{workflow_id}/steps`, and `PATCH /api/team-workflows/{workflow_id}/steps/{step_id}` are the active M14 surface.
- M14c bridge fields on workflow steps: `agent_goal`, `agent_status`, `self_report`, `verified_evidence`. Create/update schemas accept them and persist through `team_workflow_steps`.
- Standard TEAM template is fake/test execution only: planner starts with `agent_status=running`; executor/reviewer/verifier start `queued`. Real subagent spawning is deferred to M14d.
- Manual UI step status syncs fake bridge status: `active→running`, `done→done`, `blocked→failed`. Backend active-step invariant still demotes other active steps to `pending` and updates workflow `current_role`.
- `team_agent_task_updated` is the bridge observability event. Generic `team_workflow_step_updated` must redact long self-report/evidence bodies and expose only status/presence metadata.
- `/api/approvals` and `/api/tutor/classify` in test fetch lists are expected-404 regression probes for removed approval/tutor surfaces, not live frontend requirements.

## Database / Table Hints

- `app_settings` — referenced in `app/db.py`
- `chats` — referenced in `app/db.py`
- `daily_plan_items` — referenced in `app/db.py`
- `daily_plans` — referenced in `app/db.py`
- `everyday_items` — referenced in `app/db.py`
- `goal_visions` — referenced in `app/db.py`
- `memory_items` — referenced in `app/db.py`
- `messages` — referenced in `app/db.py`
- `project_files` — referenced in `app/db.py`
- `project_goals` — referenced in `app/db.py`
- `project_notes` — referenced in `app/db.py`
- `project_stage_defaults` — referenced in `app/db.py`
- `project_tasks` — referenced in `app/db.py`
- `projects` — referenced in `app/db.py`
- `run_events` — referenced in `app/db.py`
- `runs` — referenced in `app/db.py`
- `team_workflow_steps` — referenced in `app/db.py`
- `team_workflows` — referenced in `app/db.py`
- `telegram_inbox` — referenced in `app/db.py`
- `telegram_outbox` — referenced in `app/db.py`
- `messages` — referenced in `tests/test_api.py`
- `sessions` — referenced in `tests/test_api.py`

## Maintenance Rules

- Do not invent endpoints; verify in route owner files.
- If an endpoint changes, update tests and this file.
- If frontend calls an endpoint not listed under backend routes, investigate mismatch before coding.
