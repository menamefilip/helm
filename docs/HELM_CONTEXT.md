# HELM_CONTEXT

Generated: 2026-06-20 14:51:54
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

- Tutor policy/gate has been removed from live Helm: no `app/tutor_policy.py`, no `/api/tutor/classify`, no LEARN-mode tutor gating, and no tutor workflow/contract injection.
- M14 TEAM Workflow Skeleton has started and M14b UI visibility is in place: `POST /api/runs/{run_id}/team-workflow-template` initializes planner/executor/reviewer/verifier steps; Agent Console shows the run-linked TEAM panel, step statuses, active role, and manual step status controls.
- Hybrid runtime retrieval is active: `app/workspace.py` selects bounded relevant source/docs chunks from `HYBRID_RETRIEVAL_PATHS`; `app/main.py` records `retrieved_context_chunk` events and injects chunks into `input.md`.
- Learning-mode run creation now behaves like normal run creation: it records run/workflow/runtime-contract events without school-specific finished-output blocking.
- Agent Console has Basic/Expert toggle plus a TEAM Workflow panel: Basic keeps current task/team/actions/timeline/context; Expert adds deeper thinking/event detail/artifacts. Shared UI is split into `shared-ui/index.html`, `shared-ui/styles.css`, `shared-ui/app.js`; use `docs/UI_INDEX.md`.

## Key Files

- `app/main.py` — backend/api; 2218 lines; database-related, large-file: read by symbol/section/chunk, not whole, defines API routes, calls API endpoints
- `app/db.py` — data/schema; 370 lines; database-related
- `/home/filip/ObsidianVault/Bob-File-Share/helm-roadmap.html` — frontend/ui; 144 lines; database-related
- `/home/filip/ObsidianVault/Bob-File-Share/index.html` — frontend/ui; 290 lines; no special notes
- `shared-ui/app.js` — frontend/ui; 1753 lines; large-file: read by symbol/section/chunk, not whole, calls API endpoints
- `shared-ui/index.html` — frontend/ui; 290 lines; no special notes
- `shared-ui/styles.css` — frontend/ui; 1704 lines; no special notes
- `tests/test_api.py` — tests; 1977 lines; database-related, large-file: read by symbol/section/chunk, not whole, calls API endpoints
- `tests/test_sync_shared_ui.py` — tests; 56 lines; no special notes

## Large / Chunk-Only Files

- `app/main.py` — 101532 bytes, 2218 lines
- `shared-ui/app.js` — 84077 bytes, 1753 lines
- `tests/test_api.py` — 92554 bytes, 1977 lines

## Current Verification Standard

- Run the project test suite or targeted tests for changed areas.
- For web UI work, smoke in browser and check console errors.
- For generated indexes, re-run `codebase_index_profile.py` and review diffs before trusting stale docs.
