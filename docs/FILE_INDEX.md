# FILE_INDEX

Generated: 2026-12-27 15:20:39
Project: HELM
Root: `/home/filip/ObsidianVault/helm/dev`

## How To Use

- Search this file first.
- Read only the relevant source chunk after identifying the owner file.
- Keep this compact; do not paste raw source here.


## backend/api

- `app/main.py` — 489 lines; 17586 bytes; symbols: def _runtime_command, def create_app, def _require_chat, def _normalize_project_roots, def _token_refresh_monitor, def _process_token_refresh_waiters, def _workspace_entries; notes: database-related
- `app/routes/__init__.py` — 0 lines; 0 bytes
- `app/routes/chats.py` — 265 lines; 10915 bytes; symbols: def _create_run_for_chat, def list_messages, def create_message, def create_run, def create_chat_run_loop, def latest_run; routes: GET /api/chats/{chat_id}/messages, POST /api/chats/{chat_id}/messages, POST /api/chats/{chat_id}/runs, POST /api/chats/{chat_id}/run-loop, GET /api/chats/{chat_id}/runs/latest; notes: defines API routes, calls API endpoints
- `app/routes/context.py` — 71 lines; 2465 bytes; symbols: def classify_context, def context_tier_stats; routes: POST /api/context/classify, GET /api/context/tier-stats; notes: defines API routes, calls API endpoints
- `app/routes/core.py` — 171 lines; 6490 bytes; symbols: def index, def shared_ui_styles, def shared_ui_script, def events_stream, def state, def chat_context_meter, def chat_context_packet, def browse_directory; routes: GET /, GET /styles.css, GET /app.js, GET /api/events/stream, GET /api/state, GET /api/chats/{chat_id}/context-meter, GET /api/chats/{chat_id}/context-packet, GET /api/browse; notes: defines API routes, calls API endpoints
- `app/routes/everyday.py` — 63 lines; 2814 bytes; symbols: def everyday_workspace, def create_everyday_item, def update_everyday_item; routes: GET /api/everyday, POST /api/everyday/items, PATCH /api/everyday/items/{item_id}; notes: defines API routes, calls API endpoints
- `app/routes/goals.py` — 103 lines; 4996 bytes; symbols: def list_goal_visions, def create_goal_vision, def update_goal_vision, def get_daily_plan, def upsert_daily_plan, def create_daily_plan_item, def update_daily_plan_item; routes: GET /api/goals/visions, POST /api/goals/visions, PATCH /api/goals/visions/{vision_id}, GET /api/daily-plan/{date}, PUT /api/daily-plan/{date}, POST /api/daily-plan/{date}/items, PATCH /api/daily-plan/items/{item_id}; notes: defines API routes, calls API endpoints
- `app/routes/memory.py` — 111 lines; 4962 bytes; symbols: def list_memory, def create_memory_item, def update_memory_item, def _require_memory_item, def _validate_memory_links; routes: GET /api/memory, POST /api/memory, PATCH /api/memory/{memory_id}; notes: defines API routes, calls API endpoints
- `app/routes/projects.py` — 452 lines; 21882 bytes; symbols: def _require_chat, def _conn, def _require_project, def _unique_project_slug, def _require_run_with_artifacts, def _validated_stage, def _workspace_entries, def create_project, def update_project_source_root, def create_chat, def delete_chat, def delete_project; routes: POST /api/projects, PUT /api/projects/{project_id}/source-root, POST /api/projects/{project_id}/chats, DELETE /api/projects/{project_id}/chats/{chat_id}, DELETE /api/projects/{project_id}, POST /api/projects/open, GET /api/projects/{project_id}/workspace, PUT /api/projects/{project_id}/context, POST /api/projects/{project_id}/goals, PATCH /api/projects/{project_id}/goals/{goal_id}, POST /api/projects/{project_id}/tasks, PATCH /api/projects/{project_id}/tasks/{task_id}; notes: defines API routes, calls API endpoints
- `app/routes/runs.py` — 701 lines; 31788 bytes; symbols: def _build_run_telegram_report, def _read_stdout_tail, def _safe_artifact_path, def _safe_artifact_version_path, def _stage_progress, def create_run_team_workflow_template, def get_run_live_progress, def get_run_diff, def undo_run_changes, def list_run_events, def create_run_telegram_report, def get_run_stages; routes: POST /api/runs/{run_id}/team-workflow-template, GET /api/runs/{run_id}/live, GET /api/runs/{run_id}/diff, POST /api/runs/{run_id}/undo, GET /api/runs/{run_id}/events, POST /api/runs/{run_id}/telegram-report, GET /api/runs/{run_id}/stages, GET /api/runs/needs-attention, GET /api/runs/{run_id}/terminal, POST /api/runs/{run_id}/advance-stage, POST /api/runs/{run_id}/summary, GET /api/runs/{run_id}/summary; notes: defines API routes, calls API endpoints
- `app/routes/settings.py` — 48 lines; 1641 bytes; symbols: def health, def get_settings, def update_settings; routes: GET /health, GET /api/settings, PATCH /api/settings; notes: defines API routes, calls API endpoints
- `app/routes/telegram.py` — 219 lines; 10537 bytes; symbols: def telegram_sync_snapshot, def update_telegram_sync_settings, def list_telegram_inbox, def create_telegram_inbox_item, def update_telegram_inbox_item, def capture_telegram_inbox_item, def list_telegram_outbox, def create_telegram_outbox_draft, def update_telegram_outbox_draft, def _require_telegram_inbox, def _require_telegram_outbox; routes: GET /api/telegram/sync, PATCH /api/telegram/sync/settings, GET /api/telegram/inbox, POST /api/telegram/inbox, PATCH /api/telegram/inbox/{inbox_id}, POST /api/telegram/inbox/{inbox_id}/capture, GET /api/telegram/outbox, POST /api/telegram/outbox, PATCH /api/telegram/outbox/{outbox_id}; notes: database-related, defines API routes, calls API endpoints
- `app/routes/workflows.py` — 220 lines; 11664 bytes; symbols: def create_team_workflow_step, def update_team_workflow_step, def spawn_team_workflow_step, def get_team_workflow_spawn_status, def _require_team_workflow, def _require_team_workflow_step; routes: POST /api/team-workflows/{workflow_id}/steps, PATCH /api/team-workflows/{workflow_id}/steps/{step_id}, POST /api/team-workflows/{workflow_id}/steps/{step_id}/spawn, GET /api/team-workflows/{workflow_id}/steps/{step_id}/spawn; notes: defines API routes, calls API endpoints

## config

- `.github/workflows/ci.yml` — 27 lines; 552 bytes

## data/schema

- `app/db.py` — 461 lines; 23412 bytes; symbols: def connect, def row_to_dict, def _ensure_column, def _rename_legacy_bob_workspace_project, def _delete_project_if_seed_empty, def init_db, def create_or_update_run_summary, def get_run_summary, def list_run_summaries_by_project; tables: app_settings, chats, daily_plan_items, daily_plans, everyday_items, goal_visions, memory_items, messages, project_files, project_goals, project_notes, project_run_summaries; notes: database-related

## docs

- `/home/filip/ObsidianVault/helm/ui/helm-roadmap.md` — 12 lines; 459 bytes
- `HELM_ROADMAP.md` — 12 lines; 595 bytes
- `README.md` — 69 lines; 3000 bytes; notes: database-related
- `docs/ARCHITECTURE.md` — 37 lines; 1679 bytes; notes: database-related
- `docs/CODE_INDEX.md` — 307 lines; 14980 bytes
- `docs/DEV_LIVE_SPLIT.md` — 67 lines; 3612 bytes; notes: database-related
- `docs/DEV_VERIFICATION_WORKFLOW.md` — 54 lines; 3166 bytes
- `docs/HELM_GLOSSARY.md` — 37 lines; 3449 bytes; notes: database-related
- `docs/HELM_LIVE_IDE_ROADMAP.md` — 140 lines; 17922 bytes; notes: database-related
- `docs/HELM_TASK_LEDGER_TEMPLATE.md` — 49 lines; 1339 bytes
- `docs/M10-M15-plan.md` — 282 lines; 10619 bytes
- `docs/M13-light-brief.md` — 278 lines; 7298 bytes
- `docs/SECURITY.md` — 22 lines; 1523 bytes
- `docs/TOKEN_USAGE_OPTIMIZATION.md` — 67 lines; 3533 bytes
- `docs/UI_INDEX.md` — 103 lines; 4736 bytes
- `docs/agent-console-basic-expert-plan.md` — 24 lines; 1363 bytes
- `docs/helm-live-operations-manual.md` — 242 lines; 9132 bytes; notes: database-related
- `docs/plans/2026-06-03-backend-mvp.md` — 41 lines; 1342 bytes; notes: database-related
- `docs/polish-backlog.md` — 90 lines; 3507 bytes
- `docs/whitepaper_beyond_context_window.md` — 994 lines; 58069 bytes; notes: database-related
- `system/contracts/session-health.md` — 6 lines; 339 bytes

## frontend/ui

- `/home/filip/ObsidianVault/helm/ui/helm-roadmap.html` — 24 lines; 1240 bytes
- `/home/filip/ObsidianVault/helm/ui/index.html` — 281 lines; 14620 bytes
- `shared-ui/app.js` — 2316 lines; 108664 bytes; notes: large-file: read by symbol/section/chunk, not whole, calls API endpoints
- `shared-ui/index.html` — 281 lines; 14620 bytes
- `shared-ui/styles.css` — 2312 lines; 71677 bytes

## other

- `requirements-dev.txt` — 3 lines; 35 bytes
- `requirements.txt` — 5 lines; 29 bytes
- `scripts/deploy_live.sh` — 97 lines; 3191 bytes; notes: database-related
- `scripts/install_hooks.sh` — 18 lines; 552 bytes
- `scripts/verify_dev.sh` — 166 lines; 5398 bytes

## python/module

- `app/__init__.py` — 0 lines; 0 bytes
- `app/context_packet.py` — 292 lines; 11866 bytes; symbols: def _context_meter_payload, def _context_packet_payload, def _section, def _short, def _identity_context, def _project_context, def _memory_context, def _team_context, def _goals_context, def _daily_context, def _recent_messages_context, def _recent_runs_context
- `app/git_tools.py` — 182 lines; 6666 bytes; symbols: def _git_head_commit, def _run_scoped_changed_files, def _repo_diff_payload, def _undo_run_patch
- `app/payloads.py` — 325 lines; 13434 bytes; symbols: def _metadata_dict, def _everyday_item_to_dict, def _project_goal_to_dict, def _daily_plan_item_to_dict, def _daily_plan_payload, def _everyday_payload, def _telegram_inbox_to_dict, def _telegram_outbox_to_dict, def _telegram_sync_payload, def _memory_item_to_dict, def _team_workflow_step_to_dict, def _team_workflow_to_dict
- `app/runtime_bridge.py` — 1096 lines; 43024 bytes; symbols: def _register_active_process, def _unregister_active_process, def _kill_process_group, def stop_run_process, def _record_run_event, def _seconds_from_now_iso, def _matched_token_pattern, def _is_token_exhaustion_error, def _run_source_root, def _get_token_refresh_seconds, def _runtime_state_db_path, def _tool_call_summary; notes: database-related
- `app/schemas.py` — 435 lines; 15375 bytes; symbols: def _not_blank, class MessageCreate, class ChatCreate, class ProjectCreate, class ProjectOpen, class ProjectSourceRootUpdate, class ProjectContextUpdate, class GoalVisionCreate, class GoalVisionUpdate, class SettingsUpdate, class ProjectGoalCreate, class ProjectGoalUpdate
- `app/source_sandbox.py` — 209 lines; 9134 bytes; symbols: def _validate_source_root, def _source_root_runtime_command, def _source_root_profile_config_path, def _set_profile_terminal_config_values, def _restore_profile_config, def _source_root_terminal_config, def _source_root_sandbox_is_ready, def _validate_run_artifact_root, def _source_root_sandbox_environment
- `app/sse.py` — 97 lines; 3286 bytes; symbols: class SSEBroadcaster
- `app/workspace.py` — 1023 lines; 46987 bytes; symbols: def bootstrap_workspace, def ensure_file, def workspace_tree, def create_project_workspace, def render_recent_run_summaries, def _trim_to_budget, def create_run_artifacts, def _stem_hits, def _normalise_words, def classify_context_tier, def project_docs_fallback_root, def load_workflow_policies
- `scripts/backfill_tool_harvest.py` — 165 lines; 5989 bytes; symbols: def _tool_count, def _has_summary, def _stdout_for, def main
- `scripts/backup_sqlite_db.py` — 67 lines; 2128 bytes; symbols: def backup_database, def main; notes: database-related
- `scripts/demo_symbol_index_savings.py` — 116 lines; 3958 bytes; symbols: def main; notes: database-related
- `scripts/diagnose_symbol_index.py` — 138 lines; 4889 bytes; symbols: def main; notes: database-related
- `scripts/generate_code_index.py` — 171 lines; 6531 bytes; symbols: def js_symbol_name, def python_symbols, def js_symbols, def collect, def render, def main
- `scripts/helm_doc_refresh.py` — 274 lines; 10630 bytes; symbols: def file_hash, def normalized_content_hash, def run, def regenerate_code_index, def regenerate_project_index, def sync_bob_share, def sync_roadmap_state, def check_roadmap_staleness, def main
- `scripts/helm_snapshot.py` — 123 lines; 4487 bytes; symbols: def safe_label, def sha256, def should_skip, def copy_path, def source_relative, def create_snapshot, def main
- `scripts/measure_symbol_index.py` — 156 lines; 5256 bytes; symbols: def chars, def main; notes: database-related
- `scripts/repair_fabricated_summaries.py` — 144 lines; 5501 bytes; symbols: def _has_runtime_started, def _tool_count, def main; notes: database-related
- `scripts/sweep_symbol_index.py` — 157 lines; 5629 bytes; symbols: def chars, def collect_lookups, def evaluate, def main; notes: database-related
- `scripts/sync_shared_ui.py` — 76 lines; 2432 bytes; symbols: def require_roots, def copy_files, def check_files, def main
- `scripts/verify_dev_http.py` — 81 lines; 2861 bytes; symbols: class RejectRedirectHandler, def validate_base_url, def open_get, def verify, def main

## tests

- `scripts/test.sh` — 5 lines; 78 bytes
- `test-diff.txt` — 3 lines; 64 bytes
- `tests/test_api.py` — 3451 lines; 158439 bytes; symbols: def make_client, def wait_for_run_status, def test_health_returns_ok, def test_index_serves_shared_helm_ui, def test_shared_ui_split_css_and_js_are_served, def test_agent_console_has_separate_tools_and_actions_tabs, def test_shared_ui_assets_are_served, def test_state_returns_helm_only_seeded_project_and_modes, def test_mock_seed_cleanup_preserves_projects_with_user_data, def test_state_can_filter_projects_by_mode, def test_settings_expose_and_persist_appearance_theme, def test_can_create_new_chat_inside_project; tables: messages, projects, sessions; notes: database-related, large-file: read by symbol/section/chunk, not whole, calls API endpoints
- `tests/test_code_index.py` — 205 lines; 8566 bytes; symbols: def test_code_index_exists_and_is_current, def test_code_index_reports_accurate_line_counts, def test_code_index_line_numbers_resolve_to_the_symbol, def test_index_covers_the_files_that_drove_the_grep_cost, def test_generator_is_idempotent, def test_no_test_writes_the_committed_index, def test_precommit_hook_is_version_controlled_and_executable, def test_precommit_hook_regenerates_and_stages_the_index
- `tests/test_context_tiers.py` — 279 lines; 12716 bytes; symbols: class TestTierClassification, class TestTierBudgets, class TestAdaptiveInputRendering, class TestTierApiAndLogging, class TestSlovakInflectionAndFalsePositives, class TestAutoSummarySecretHygiene, class TestTunedAgainstRealPromptHistory; notes: calls API endpoints
- `tests/test_dev_prod_split.py` — 225 lines; 9017 bytes; symbols: def _env, def _directive, def test_shared_ui_root_is_configurable, def test_shared_ui_root_env_override_is_honoured, def test_live_unit_does_not_serve_the_development_repo, def test_live_database_lives_outside_every_git_checkout, def test_dev_and_live_do_not_share_state, def test_deploy_script_exists_and_is_not_a_plain_file_copy, def test_deploy_script_refuses_a_dirty_tree_and_backs_up_the_db, def test_deploy_script_uses_expanded_home_paths, def test_deploy_script_fetches_current_dev_and_refuses_dirty_live, def test_health_reports_which_environment_it_is; notes: database-related
- `tests/test_doc_refresh.py` — 263 lines; 10669 bytes; symbols: def run_script, def make_refresh_fixture, def test_dry_run_does_not_modify_files, def test_dry_run_reports_drift_without_writing, def test_dry_run_ignores_generated_timestamp_only, def test_normalized_content_hash_ignores_json_generated_at, def test_apply_does_not_rewrite_timestamp_only_indexes, def test_apply_regenerates_only_fixture_docs_and_mirrors, def test_roadmap_staleness_detection, def test_roadmap_sync_replaces_every_state_marker, def test_apply_propagates_code_index_generator_failure, def test_all_doc_outputs_exist
- `tests/test_helm_snapshot.py` — 22 lines; 728 bytes; symbols: def test_snapshot_includes_roadmap_scripts_and_tracked_ui_source, def test_snapshot_manifest_labels_use_current_helm_roots
- `tests/test_run_lifecycle.py` — 100 lines; 4785 bytes; symbols: def _run_to_completion, class TestGreenRunsSelfComplete, class TestSafetyGate, class TestStuckRunRecovery; notes: calls API endpoints
- `tests/test_shared_ui_static.py` — 320 lines; 14100 bytes; symbols: def test_sidebar_folder_tree_is_live_not_hardcoded, def test_sidebar_folder_tree_renders_and_expands_from_api, def test_duplicate_map_tab_tree_removed, def test_quest_tab_uses_theme_variables_for_shell_and_rows, def test_chat_slash_commands_are_handled_client_side_before_runtime, def test_agent_console_has_progress_and_diff_tabs, def test_map_tab_has_no_duplicate_file_tree, def test_app_js_wires_progress_diff_and_tree, def test_m16_panels_have_styles, def test_tier_badge_present_in_ui, def test_tier_badge_styled, def test_tier_preview_and_override_wired; notes: calls API endpoints
- `tests/test_sqlite_backup.py` — 27 lines; 996 bytes; symbols: def test_online_backup_contains_committed_wal_rows; tables: records; notes: database-related
- `tests/test_sse.py` — 96 lines; 2837 bytes; symbols: async def test_broadcaster_register_unregister, async def test_broadcast_delivers_to_client, async def test_broadcast_to_multiple_clients, async def test_slow_client_is_dropped, def test_broadcast_sync_no_loop, class TestSSEEndpoint
- `tests/test_symbol_index.py` — 320 lines; 12947 bytes; symbols: def _make_repo, def test_symbol_lookup_finds_python_symbol_with_line_number, def test_symbol_lookup_finds_js_symbol, def test_symbol_lookup_is_bounded, def test_symbol_lookup_returns_nothing_for_unrelated_prompt, def test_render_symbol_index_gives_actionable_read_instruction, def test_render_symbol_index_empty_is_empty_string, def test_partial_word_match_does_not_emit_symbols, def test_exact_symbol_mention_still_matches, def test_scores_are_exact_match_strength, def test_prompt_naming_no_real_symbol_costs_nothing, def test_local_variables_are_not_indexed_as_symbols
- `tests/test_sync_shared_ui.py` — 71 lines; 2659 bytes; symbols: def test_sync_shared_ui_push_pull_and_check, def test_sync_shared_ui_missing_source_fails, def test_chat_renderer_does_not_limit_history_to_last_four_messages
- `tests/test_terminal_panel.py` — 105 lines; 4889 bytes; symbols: def _run, class TestTerminalEndpoint, class TestTerminalUiWiring; notes: calls API endpoints
- `tests/test_tool_harvest_fix.py` — 145 lines; 7275 bytes; symbols: def _make_realistic_state_db, def _tool_events, class TestRoleToolRowsAreHarvested, class TestBackfillDryRunSafety; tables: messages, sessions; notes: database-related, calls API endpoints
- `tests/test_verify_dev_http.py` — 45 lines; 1331 bytes; symbols: def test_http_get_rejects_redirect_without_contacting_target, def test_smoke_base_url_rejects_non_dev_origin
- `tests/test_verify_dev_script.py` — 62 lines; 1956 bytes; symbols: def test_preflight_only_writes_compact_report_under_configured_scratch, def test_http_smoke_is_pinned_to_local_dev_port, def test_help_lists_read_only_optional_http_smoke
