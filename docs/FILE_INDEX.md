# FILE_INDEX

Generated: 2026-06-18 17:32:08
Project: HELM
Root: `/home/filip/bob-workspace`

## How To Use

- Search this file first.
- Read only the relevant source chunk after identifying the owner file.
- Keep this compact; do not paste raw source here.


## backend/api

- `app/main.py` — 2208 lines; 100975 bytes; symbols: def create_app, def _require_chat, def _everyday_item_to_dict, def _validate_iso_date, def _reject_null_fields, def _require_goal_vision, def _require_project_goal, def _validate_project_goal_links, def _project_goal_to_dict, def _get_or_create_daily_plan, def _validate_daily_plan_links, def _daily_plan_item_to_dict; routes: GET /, GET /health, GET /api/state, GET /api/settings, PATCH /api/settings, GET /api/chats/{chat_id}/context-meter, GET /api/chats/{chat_id}/context-packet, GET /api/goals/visions, POST /api/goals/visions, PATCH /api/goals/visions/{vision_id}, GET /api/daily-plan/{date}, PUT /api/daily-plan/{date}; notes: database-related, large-file: read by symbol/section/chunk, not whole, defines API routes, calls API endpoints

## data/schema

- `app/db.py` — 388 lines; 19607 bytes; symbols: def connect, def row_to_dict, def _ensure_column, def _rename_legacy_bob_workspace_project, def _delete_project_if_seed_empty, def init_db; tables: app_settings, approvals, chats, daily_plan_items, daily_plans, everyday_items, goal_visions, memory_items, messages, project_files, project_goals, project_notes; notes: database-related

## docs

- `/home/filip/ObsidianVault/Bob-File-Share/helm-roadmap.md` — 253 lines; 12545 bytes; notes: database-related
- `README.md` — 27 lines; 535 bytes
- `docs/M10-M15-plan.md` — 309 lines; 11400 bytes
- `docs/M13-light-brief.md` — 278 lines; 7298 bytes
- `docs/plans/2026-06-03-backend-mvp.md` — 41 lines; 1342 bytes; notes: database-related
- `docs/polish-backlog.md` — 88 lines; 3283 bytes

## frontend/ui

- `/home/filip/ObsidianVault/Bob-File-Share/helm-roadmap.html` — 143 lines; 11200 bytes; notes: database-related
- `/home/filip/ObsidianVault/Bob-File-Share/index.html` — 3653 lines; 153126 bytes; notes: large-file: read by symbol/section/chunk, not whole, calls API endpoints

## other

- `shared-ui/index.html` — HTML shell for shared Helm UI; syncs to Bob-File-Share
- `shared-ui/styles.css` — shared Helm UI styles
- `shared-ui/app.js` — shared Helm UI browser logic
- `docs/HELM_SYSTEM_MAP.md` — first-stop source-of-truth routing and safe-read rules
- `docs/HELM_CONTEXT.md` — compact current project/runtime context
- Runtime hybrid retrieval allowlist is in `app/workspace.py` as `HYBRID_RETRIEVAL_PATHS`; retrieved chunks are rendered into `input.md` and audited as `retrieved_context_chunk` events.
- `docs/UI_INDEX.md` — first-stop map for UI sections/symbols
- `docs/TOKEN_USAGE_OPTIMIZATION.md` — token discipline for UI, skills, and session search
- `requirements.txt` — 5 lines; 29 bytes

## python/module

- `app/__init__.py` — 0 lines; 0 bytes
- `app/schemas.py` — 383 lines; 13393 bytes; symbols: def _not_blank, class MessageCreate, class ChatCreate, class ProjectCreate, class ProjectContextUpdate, class GoalVisionCreate, class GoalVisionUpdate, class SettingsUpdate, class ProjectGoalCreate, class ProjectGoalUpdate, class DailyPlanUpdate, class DailyPlanItemCreate
- `app/workspace.py` — 549 lines; 28815 bytes; symbols: def bootstrap_workspace, def ensure_file, def workspace_tree, def create_project_workspace, def create_run_artifacts, def load_workflow_policies, def render_workflow_policies, def render_run_contract, def runtime_contract_paths, def load_runtime_contracts, def render_runtime_contracts, def list_artifacts; hybrid retrieval owner: `HYBRID_RETRIEVAL_PATHS`, `load_retrieved_context_chunks`, `render_retrieved_context`
- `scripts/helm_snapshot.py` — 120 lines; 4402 bytes; symbols: def safe_label, def sha256, def should_skip, def copy_path, def source_relative, def create_snapshot, def main

## tests

- `tests/test_api.py` — 1957 lines; 91544 bytes; symbols: def make_client, def wait_for_run_status, def test_health_returns_ok, def test_index_serves_shared_helm_ui, def test_shared_ui_assets_are_served, def test_state_returns_helm_only_seeded_project_and_modes, def test_mock_seed_cleanup_preserves_projects_with_user_data, def test_state_can_filter_projects_by_mode, def test_settings_expose_and_persist_appearance_theme, def test_can_create_new_chat_inside_project, def test_create_project_ignores_client_supplied_root_path; notes: database-related, large-file: read by symbol/section/chunk, not whole, calls API endpoints
