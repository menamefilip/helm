# HELM_CONTEXT

Generated: 2026-07-26 19:40 UTC
Project: HELM
Root: `/home/filip/bob-workspace`

## Purpose

Compact current-state context for agents working in this codebase. Read this before inspecting source files. Prefer the indexes below over whole-file reads.

## Operating Rules

- Treat `HELM_SYSTEM_MAP.md`, this file, `FILE_INDEX.md`, `API_INDEX.md`, `UI_INDEX.md`, and `TOKEN_USAGE_OPTIMIZATION.md` as the first-stop runtime/project map.
- Runtime injects context in layers: navigation maps → hybrid retrieved source chunks → workflow governance → runtime contracts → prompt.
- Hybrid retrieval is deterministic and low-overhead: fixed allowlist, keyword/symbol/heading scoring, bounded chunks, no embeddings/vector DB.
- For files marked large, inspect symbols/headings first and read bounded chunks.
- Do not rely on old chat history when this index exists; verify against code.
- For UI changes, run syntax checks, sync `shared-ui/*` to Bob-File-Share, and browser smoke tests when applicable.
- For backend/API changes, update tests and `API_INDEX.md` together.

## Detected Shape

- Scanned files: 24
- API routes detected: 64
- Frontend fetch calls detected: 86
- DB/table hints detected: 22
- Large files: 3

## Current Milestone / Routing Notes

- **M16 Helm-as-coding-tool is complete.** Helm now harvests real tool activity from the runtime agent's own Hermes state.db (`_harvest_runtime_tool_events`, default `~/.hermes/profiles/helmdev/state.db`, override `HELM_RUNTIME_STATE_DB`) instead of depending on the agent writing `runtime-events.jsonl`. This fixed the long-standing "Tools 0" bug (run #17: 0 -> 94 events). Harvest is idempotent via `external_message_id` and serialised by `_TOOL_HARVEST_LOCK`.
- Runtime stdout is now teed line-by-line to `<artifact>/runtime-stdout.log`; `GET /api/runs/{id}/live` serves status/stdout_tail/tool_count/tools_recent for streaming progress. **Do not revert to `capture_output=True`** and **do not read stderr after the stdout loop** — that deadlocks on the ~64KB pipe buffer. Timeout is enforced by a watchdog `threading.Timer` kill, not an in-loop deadline check.
- Tool summaries are secret-scrubbed (`_scrub_secrets`) for `command`/`url`/`query`/`goal` before being persisted to run_events.
- `GET /api/runs/{id}/diff` is **repo-wide** (`git diff HEAD`), not run-isolated; it returns `scope: "repo_working_tree"`. Runs record no base commit, so `run_id` is contextual only.
- `GET /api/workspace/tree` accepts `path`/`depth`, guards traversal, and carries a symlink-cycle visited set. MAP tab renders this as a real CODEBASE tree.
- helmdev profile has fallback providers: `omniroute` -> `nous` (main Hermes falls back to `omniroute`). Long runs no longer die on a single provider 429.
- Next milestone: **M17 — terminal panel + adaptive context sizing** (input.md is a fixed ~34KB regardless of prompt size).

- **M15a persistent project run summaries is complete.** `project_run_summaries` table added with fields: run_id (unique), project_id, summary, changes, tests, next_actions. API endpoints: POST/GET `/api/runs/{id}/summary`, GET `/api/projects/{id}/run-summaries`. Project Workspace includes `run_summaries` section. Context packet shows summary + next_actions in Recent runs section. 8 TDD tests, 102 total passing.
- M14c fake/test TEAM execution bridge is complete. `team_workflow_steps` now carries `agent_goal`, `agent_status`, `self_report`, and `verified_evidence`; the TEAM template seeds planner as `running` and other roles as `queued`. Manual UI step transitions sync fake agent status (`active→running`, `done→done`, `blocked→failed`).
- Keep self-reports and verified evidence separate. Generic `team_workflow_step_updated` events should not include raw long report/evidence bodies; `team_agent_task_updated` carries bridge status/presence metadata for observability.
- Next milestone is **M14d — Real TEAM execution/spawn bridge** after M15a unless Filip explicitly reorders.
- Tutor policy/gate has been removed from live Helm: no `app/tutor_policy.py`, no `/api/tutor/classify`, no LEARN-mode tutor gating, and no tutor workflow/contract injection. Tests may still probe removed routes as expected-404 regressions.
- Hybrid runtime retrieval is active: `app/workspace.py` selects bounded relevant source/docs chunks from `HYBRID_RETRIEVAL_PATHS`; `app/main.py` records `retrieved_context_chunk` events and injects chunks into `input.md`.
- Learning-mode run creation now behaves like normal run creation: it records run/workflow/runtime-contract events without school-specific finished-output blocking.
- Agent Console has Basic/Expert toggle plus a TEAM Workflow panel: Basic keeps current task/team/actions/timeline/context; Expert adds compact deeper thinking/event detail/artifacts plus TEAM bridge indicators. Shared UI is split into `shared-ui/index.html`, `shared-ui/styles.css`, `shared-ui/app.js`; use `docs/UI_INDEX.md`.

## Key Files

- `app/main.py` — backend/api; 2279 lines; database-related, large-file: read by symbol/section/chunk, not whole, defines API routes, calls API endpoints
- `app/db.py` — data/schema; 378 lines; database-related
- `/home/filip/ObsidianVault/Bob-File-Share/helm-roadmap.html` — frontend/ui; 147 lines; database-related
- `/home/filip/ObsidianVault/Bob-File-Share/index.html` — frontend/ui; 292 lines; no special notes
- `shared-ui/app.js` — frontend/ui; 1863 lines; large-file: read by symbol/section/chunk, not whole, calls API endpoints
- `shared-ui/index.html` — frontend/ui; 292 lines; no special notes
- `shared-ui/styles.css` — frontend/ui; 1770 lines; no special notes
- `tests/test_api.py` — tests; 2095 lines; database-related, large-file: read by symbol/section/chunk, not whole, calls API endpoints
- `tests/test_sync_shared_ui.py` — tests; 56 lines; no special notes

## Large / Chunk-Only Files

- `app/main.py` — 105828 bytes, 2279 lines
- `shared-ui/app.js` — 89728 bytes, 1863 lines
- `tests/test_api.py` — 98078 bytes, 2095 lines

## Current Verification Standard

- Run the project test suite or targeted tests for changed areas.
- For web UI work, smoke in browser and check console errors.
- For generated indexes, re-run `codebase_index_profile.py` and review diffs before trusting stale docs.
