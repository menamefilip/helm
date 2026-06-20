# HELM_CONTEXT

Generated: 2026-06-19 current-session-refresh
Project: HELM
Root: `/home/filip/bob-workspace`

## Purpose

Compact current-state context for agents working in this codebase. Read this before inspecting source files. Prefer the indexes below over whole-file reads.

## Operating Rules

- Treat `HELM_SYSTEM_MAP.md`, this file, `FILE_INDEX.md`, `API_INDEX.md`, `UI_INDEX.md`, and `TOKEN_USAGE_OPTIMIZATION.md` as the first-stop runtime/project map.
- Runtime also injects a lightweight `## Retrieved relevant chunks` section selected by hybrid keyword/symbol/heading retrieval from source/docs; treat those chunks as starting evidence and read bounded source ranges before editing.
- Do not rely on old chat history when this index exists; verify against code.
- For UI changes, run syntax checks and browser smoke tests when applicable.
- For backend/API changes, update tests and `API_INDEX.md` together.

## Detected Shape

- Scanned files: 17+ docs updated after Tutor removal / Console Basic-Expert
- API routes detected: 68
- Frontend fetch calls detected: 91; UI source split into tracked shared-ui files
- DB/table hints detected: 23
- Large files: 3

## Current Milestone / Routing Notes

- Tutor policy/gate has been removed from live Helm: no `app/tutor_policy.py`, no `/api/tutor/classify`, no LEARN-mode tutor gating, and no tutor workflow/contract injection.
- M14 TEAM Workflow Skeleton has started: `POST /api/runs/{run_id}/team-workflow-template` initializes planner/executor/reviewer/verifier steps with explicit self-report vs verified-evidence boundary.
- Learning-mode run creation now behaves like normal run creation: it records run/workflow/runtime-contract events without school-specific finished-output blocking.
- Agent Console has Basic/Expert toggle: Basic keeps status/context/artifacts/controls; Expert hides current/context/artifact identity blocks and prioritizes safe Thinking summaries + Tool Calls. Shared UI is split into `shared-ui/index.html`, `shared-ui/styles.css`, `shared-ui/app.js`; use `docs/UI_INDEX.md`.

## Key Files

- `app/main.py` — backend/api; 2390 lines; database-related, large-file: read by symbol/section/chunk, not whole, defines API routes, calls API endpoints
- `app/db.py` — data/schema; 388 lines; database-related
- `/home/filip/ObsidianVault/Bob-File-Share/helm-roadmap.html` — frontend/ui; 143 lines; database-related
- `/home/filip/ObsidianVault/Bob-File-Share/index.html` — frontend/ui; 3699 lines; large-file: read by symbol/section/chunk, not whole, calls API endpoints
- `tests/test_api.py` — tests; 1856 lines; database-related, large-file: read by symbol/section/chunk, not whole, calls API endpoints
- `docs/agent-console-basic-expert-plan.md` — current Basic/Expert Agent Console direction and next-step plan

## Large / Chunk-Only Files

- `app/main.py` — 109544 bytes, 2390 lines
- `/home/filip/ObsidianVault/Bob-File-Share/index.html` — 155242 bytes, 3699 lines
- `tests/test_api.py` — 87061 bytes, 1856 lines

## Current Verification Standard

- Run the project test suite or targeted tests for changed areas.
- For web UI work, smoke in browser and check console errors.
- For generated indexes, re-run `codebase_index_profile.py` and review diffs before trusting stale docs.
