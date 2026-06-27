# FILE_INDEX

Generated: 2026-06-27 20:11:58
Project: HELM
Root: `/home/filip/bob-workspace`

## How To Use

- Search this file first.
- Read only the relevant source chunk after identifying the owner file.
- Keep this compact; do not paste raw source here.



## Current Ownership Notes

- TEAM bridge backend/API: inspect `app/db.py` (`team_workflow_steps` columns), `app/schemas.py` (`TeamWorkflowStepCreate/Update`), and bounded chunks around TEAM routes in `app/main.py` before changing M14 behavior.
- TEAM bridge UI: inspect `shared-ui/app.js` symbols `renderTeamWorkflowPanel`, `renderTeamStep`, `createTeamWorkflowTemplate`, `updateTeamStepStatus`, `eventTitle`, and `payloadDetail`; inspect `shared-ui/index.html` for the Expert compact strip and `shared-ui/styles.css` for TEAM/Expert compact styles.
- Runtime/context stack: inspect `app/workspace.py` map/retrieval functions and `app/main.py` run creation/runtime event sections before modifying runtime prompts.
- Roadmap mirror lives outside git at `/home/filip/ObsidianVault/Bob-File-Share/helm-roadmap.md`; keep it consistent with `docs/HELM_CONTEXT.md` after milestones.

## backend/api

- `app/main.py` — 2279 lines; 105828 bytes; symbols: def _runtime_command, def create_app, def _require_chat, def _everyday_item_to_dict, def _validate_iso_date, def _reject_null_fields, def _require_goal_vision, def _require_project_goal, def _validate_project_goal_links, def _project_goal_to_dict, def _get_or_create_daily_plan, def _validate_daily_plan_links; routes: GET /, GET /styles.css, GET /app.js, GET /health, GET /api/state, GET /api/settings, PATCH /api/settings, GET /api/chats/{chat_id}/context-meter, GET /api/chats/{chat_id}/context-packet, GET /api/goals/visions, POST /api/goals/visions, PATCH /api/goals/visions/{vision_id}; notes: database-related, large-file: read by symbol/section/chunk, not whole, defines API routes, calls API endpoints

## data/schema

- `app/db.py` — 378 lines; 19362 bytes; symbols: def connect, def row_to_dict, def _ensure_column, def _rename_legacy_bob_workspace_project, def _delete_project_if_seed_empty, def init_db; tables: app_settings, chats, daily_plan_items, daily_plans, everyday_items, goal_visions, memory_items, messages, project_files, project_goals, project_notes, project_stage_defaults; notes: database-related

## docs

- `/home/filip/ObsidianVault/Bob-File-Share/helm-roadmap.md` — 282 lines; 14939 bytes; notes: database-related
- `README.md` — 27 lines; 553 bytes
- `docs/M10-M15-plan.md` — 310 lines; 11627 bytes
- `docs/M13-light-brief.md` — 278 lines; 7298 bytes
- `docs/TOKEN_USAGE_OPTIMIZATION.md` — 65 lines; 3272 bytes
- `docs/UI_INDEX.md` — 81 lines; 3399 bytes
- `docs/agent-console-basic-expert-plan.md` — 20 lines; 994 bytes
- `docs/plans/2026-06-03-backend-mvp.md` — 41 lines; 1342 bytes; notes: database-related
- `docs/polish-backlog.md` — 88 lines; 3283 bytes

## frontend/ui

- `/home/filip/ObsidianVault/Bob-File-Share/helm-roadmap.html` — 147 lines; 11647 bytes; notes: database-related
- `/home/filip/ObsidianVault/Bob-File-Share/index.html` — 292 lines; 14751 bytes
- `shared-ui/app.js` — 1863 lines; 89728 bytes; notes: large-file: read by symbol/section/chunk, not whole, calls API endpoints
- `shared-ui/index.html` — 292 lines; 14751 bytes
- `shared-ui/styles.css` — 1770 lines; 55977 bytes

## other

- `requirements.txt` — 5 lines; 29 bytes

## python/module

- `app/__init__.py` — 0 lines; 0 bytes
- `app/schemas.py` — 388 lines; 13912 bytes; symbols: def _not_blank, class MessageCreate, class ChatCreate, class ProjectCreate, class ProjectContextUpdate, class GoalVisionCreate, class GoalVisionUpdate, class SettingsUpdate, class ProjectGoalCreate, class ProjectGoalUpdate, class DailyPlanUpdate, class DailyPlanItemCreate
- `app/workspace.py` — 550 lines; 28815 bytes; symbols: def bootstrap_workspace, def ensure_file, def workspace_tree, def create_project_workspace, def create_run_artifacts, def project_docs_fallback_root, def load_workflow_policies, def load_project_map_docs, def render_context_navigation, def _retrieval_roots, def _query_terms, def _chunk_anchor
- `scripts/helm_snapshot.py` — 120 lines; 4402 bytes; symbols: def safe_label, def sha256, def should_skip, def copy_path, def source_relative, def create_snapshot, def main
- `scripts/sync_shared_ui.py` — 76 lines; 2422 bytes; symbols: def require_roots, def copy_files, def check_files, def main

## tests

- `tests/test_api.py` — 2095 lines; 98078 bytes; symbols: def make_client, def wait_for_run_status, def test_health_returns_ok, def test_index_serves_shared_helm_ui, def test_shared_ui_split_css_and_js_are_served, def test_agent_console_has_separate_tools_and_actions_tabs, def test_shared_ui_assets_are_served, def test_state_returns_helm_only_seeded_project_and_modes, def test_mock_seed_cleanup_preserves_projects_with_user_data, def test_state_can_filter_projects_by_mode, def test_settings_expose_and_persist_appearance_theme, def test_can_create_new_chat_inside_project; tables: messages, sessions; notes: database-related, large-file: read by symbol/section/chunk, not whole, calls API endpoints
- `tests/test_sync_shared_ui.py` — 56 lines; 2044 bytes; symbols: def test_sync_shared_ui_push_pull_and_check, def test_sync_shared_ui_missing_source_fails, def test_chat_renderer_does_not_limit_history_to_last_four_messages
