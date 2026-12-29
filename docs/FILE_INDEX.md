# FILE_INDEX

Generated: 2026-12-29 21:47:36
Project: HELM
Root: `/home/filip/ObsidianVault/helm/dev`

## How To Use

- Search this file first.
- Read only the relevant source chunk after identifying the owner file.
- Keep this compact; do not paste raw source here.


## backend/api

- `app/main.py` — 495 lines; 17903 bytes; symbols: def _runtime_command, def create_app, def _require_chat, def _normalize_project_roots, def _token_refresh_monitor, def _process_token_refresh_waiters, def _workspace_entries; notes: database-related
- `app/routes/__init__.py` — 0 lines; 0 bytes
- `app/routes/chats.py` — 284 lines; 11726 bytes; symbols: def _recent_chat_transcript, def _create_run_for_chat, def list_messages, def create_message, def create_run, def create_chat_run_loop, def latest_run; routes: GET /api/chats/{chat_id}/messages, POST /api/chats/{chat_id}/messages, POST /api/chats/{chat_id}/runs, POST /api/chats/{chat_id}/run-loop, GET /api/chats/{chat_id}/runs/latest; notes: defines API routes, calls API endpoints
- `app/routes/context.py` — 71 lines; 2465 bytes; symbols: def classify_context, def context_tier_stats; routes: POST /api/context/classify, GET /api/context/tier-stats; notes: defines API routes, calls API endpoints
- `app/routes/core.py` — 177 lines; 6848 bytes; symbols: def index, def shared_ui_styles, def shared_ui_script, def events_stream, def state, def chat_context_meter, def chat_context_packet, def browse_directory; routes: GET /, GET /styles.css, GET /app.js, GET /api/events/stream, GET /api/state, GET /api/chats/{chat_id}/context-meter, GET /api/chats/{chat_id}/context-packet, GET /api/browse; notes: defines API routes, calls API endpoints
- `app/routes/everyday.py` — 63 lines; 2814 bytes; symbols: def everyday_workspace, def create_everyday_item, def update_everyday_item; routes: GET /api/everyday, POST /api/everyday/items, PATCH /api/everyday/items/{item_id}; notes: defines API routes, calls API endpoints
- `app/routes/goals.py` — 103 lines; 4996 bytes; symbols: def list_goal_visions, def create_goal_vision, def update_goal_vision, def get_daily_plan, def upsert_daily_plan, def create_daily_plan_item, def update_daily_plan_item; routes: GET /api/goals/visions, POST /api/goals/visions, PATCH /api/goals/visions/{vision_id}, GET /api/daily-plan/{date}, PUT /api/daily-plan/{date}, POST /api/daily-plan/{date}/items, PATCH /api/daily-plan/items/{item_id}; notes: defines API routes, calls API endpoints
- `app/routes/memory.py` — 111 lines; 4962 bytes; symbols: def list_memory, def create_memory_item, def update_memory_item, def _require_memory_item, def _validate_memory_links; routes: GET /api/memory, POST /api/memory, PATCH /api/memory/{memory_id}; notes: defines API routes, calls API endpoints
- `app/routes/projects.py` — 750 lines; 35623 bytes; symbols: def _require_chat, def _conn, def _require_project, def _unique_project_slug, def _require_run_with_artifacts, def _validated_stage, def _workspace_entries, def create_project, def update_project_source_root, def create_chat, def delete_chat, def delete_project; routes: POST /api/projects, PUT /api/projects/{project_id}/source-root, POST /api/projects/{project_id}/chats, DELETE /api/projects/{project_id}/chats/{chat_id}, DELETE /api/projects/{project_id}, POST /api/projects/open, GET /api/projects/{project_id}/workspace, PUT /api/projects/{project_id}/context, POST /api/projects/{project_id}/goals, PATCH /api/projects/{project_id}/goals/{goal_id}, POST /api/projects/{project_id}/tasks, PATCH /api/projects/{project_id}/tasks/{task_id}; notes: defines API routes, calls API endpoints
- `app/routes/runs.py` — 855 lines; 38482 bytes; symbols: def _build_run_telegram_report, def _read_stdout_tail, def _safe_artifact_path, def _safe_artifact_version_path, def _stage_progress, def create_run_team_workflow_template, def get_run_live_progress, def get_run_diff, def undo_run_changes, def revert_run_file, def list_run_events, def create_run_telegram_report; routes: POST /api/runs/{run_id}/team-workflow-template, GET /api/runs/{run_id}/live, GET /api/runs/{run_id}/diff, POST /api/runs/{run_id}/undo, POST /api/runs/{run_id}/revert-file, GET /api/runs/{run_id}/events, POST /api/runs/{run_id}/telegram-report, GET /api/runs/{run_id}/stages, GET /api/runs/needs-attention, GET /api/runs/{run_id}/terminal, POST /api/runs/{run_id}/advance-stage, POST /api/runs/{run_id}/summary; notes: database-related, defines API routes, calls API endpoints
- `app/routes/settings.py` — 70 lines; 2538 bytes; symbols: def health, def runtime_model, def get_settings, def update_settings; routes: GET /health, GET /api/runtime/model, GET /api/settings, PATCH /api/settings; notes: defines API routes, calls API endpoints
- `app/routes/telegram.py` — 219 lines; 10537 bytes; symbols: def telegram_sync_snapshot, def update_telegram_sync_settings, def list_telegram_inbox, def create_telegram_inbox_item, def update_telegram_inbox_item, def capture_telegram_inbox_item, def list_telegram_outbox, def create_telegram_outbox_draft, def update_telegram_outbox_draft, def _require_telegram_inbox, def _require_telegram_outbox; routes: GET /api/telegram/sync, PATCH /api/telegram/sync/settings, GET /api/telegram/inbox, POST /api/telegram/inbox, PATCH /api/telegram/inbox/{inbox_id}, POST /api/telegram/inbox/{inbox_id}/capture, GET /api/telegram/outbox, POST /api/telegram/outbox, PATCH /api/telegram/outbox/{outbox_id}; notes: database-related, defines API routes, calls API endpoints
- `app/routes/terminal.py` — 112 lines; 4023 bytes; symbols: def _require_session_source_root, def start_terminal_session, def stop_terminal_session, async def terminal_socket; routes: POST /api/projects/{project_id}/terminal/sessions, POST /api/terminal/sessions/{session_id}/stop, WEBSOCKET /api/terminal/sessions/{session_id}; notes: defines API routes, calls API endpoints
- `app/routes/workflows.py` — 220 lines; 11664 bytes; symbols: def create_team_workflow_step, def update_team_workflow_step, def spawn_team_workflow_step, def get_team_workflow_spawn_status, def _require_team_workflow, def _require_team_workflow_step; routes: POST /api/team-workflows/{workflow_id}/steps, PATCH /api/team-workflows/{workflow_id}/steps/{step_id}, POST /api/team-workflows/{workflow_id}/steps/{step_id}/spawn, GET /api/team-workflows/{workflow_id}/steps/{step_id}/spawn; notes: defines API routes, calls API endpoints

## config

- `.github/workflows/ci.yml` — 27 lines; 552 bytes

## data/schema

- `app/db.py` — 462 lines; 23498 bytes; symbols: def connect, def row_to_dict, def _ensure_column, def _rename_legacy_bob_workspace_project, def _delete_project_if_seed_empty, def init_db, def create_or_update_run_summary, def get_run_summary, def list_run_summaries_by_project; tables: app_settings, chats, daily_plan_items, daily_plans, everyday_items, goal_visions, memory_items, messages, project_files, project_goals, project_notes, project_run_summaries; notes: database-related

## docs

- `/home/filip/ObsidianVault/helm/ui/helm-roadmap.md` — 12 lines; 459 bytes
- `HELM_ROADMAP.md` — 12 lines; 595 bytes
- `README.md` — 69 lines; 3000 bytes; notes: database-related
- `docs/ARCHITECTURE.md` — 37 lines; 1679 bytes; notes: database-related
- `docs/CODE_INDEX.md` — 400 lines; 19800 bytes
- `docs/DEV_LIVE_SPLIT.md` — 67 lines; 3612 bytes; notes: database-related
- `docs/DEV_VERIFICATION_WORKFLOW.md` — 54 lines; 3166 bytes
- `docs/HELM_GLOSSARY.md` — 37 lines; 3449 bytes; notes: database-related
- `docs/HELM_LIVE_IDE_ROADMAP.md` — 545 lines; 41027 bytes; notes: database-related
- `docs/HELM_TASK_LEDGER_TEMPLATE.md` — 49 lines; 1339 bytes
- `docs/M10-M15-plan.md` — 282 lines; 10619 bytes
- `docs/M13-light-brief.md` — 278 lines; 7298 bytes
- `docs/SECURITY.md` — 22 lines; 1523 bytes
- `docs/TOKEN_USAGE_OPTIMIZATION.md` — 67 lines; 3533 bytes
- `docs/UI_INDEX.md` — 66 lines; 3251 bytes
- `docs/agent-console-basic-expert-plan.md` — 24 lines; 1363 bytes
- `docs/helm-live-operations-manual.md` — 242 lines; 9132 bytes; notes: database-related
- `docs/plans/2026-06-03-backend-mvp.md` — 41 lines; 1342 bytes; notes: database-related
- `docs/polish-backlog.md` — 90 lines; 3507 bytes
- `docs/whitepaper_beyond_context_window.md` — 994 lines; 58069 bytes; notes: database-related
- `system/contracts/session-health.md` — 6 lines; 339 bytes

## frontend/ui

- `/home/filip/ObsidianVault/helm/ui/helm-roadmap.html` — 24 lines; 1240 bytes
- `/home/filip/ObsidianVault/helm/ui/index.html` — 347 lines; 19675 bytes
- `shared-ui/app.js` — 3273 lines; 152681 bytes; notes: large-file: read by symbol/section/chunk, not whole, calls API endpoints
- `shared-ui/index.html` — 347 lines; 19675 bytes
- `shared-ui/styles.css` — 2721 lines; 88966 bytes; notes: large-file: read by symbol/section/chunk, not whole
- `shared-ui/ui/boot.js` — 813 lines; 37985 bytes; notes: calls API endpoints
- `shared-ui/ui/chat.js` — 249 lines; 9729 bytes
- `shared-ui/ui/composer.js` — 149 lines; 6499 bytes; notes: calls API endpoints
- `shared-ui/ui/console.js` — 624 lines; 30658 bytes
- `shared-ui/ui/events.js` — 250 lines; 15023 bytes
- `shared-ui/ui/everyday.js` — 87 lines; 4258 bytes; notes: calls API endpoints
- `shared-ui/ui/fileviewer.js` — 166 lines; 6618 bytes; notes: calls API endpoints
- `shared-ui/ui/projects.js` — 192 lines; 8546 bytes
- `shared-ui/ui/settings.js` — 41 lines; 1354 bytes; notes: calls API endpoints
- `shared-ui/ui/state.js` — 111 lines; 5662 bytes
- `shared-ui/ui/tree.js` — 395 lines; 16705 bytes; notes: calls API endpoints
- `shared-ui/ui/view.js` — 94 lines; 4314 bytes
- `shared-ui/ui/workspace.js` — 114 lines; 5330 bytes
- `shared-ui/vendor/monaco/base/worker/workerMain.js` — 24 lines; 376515 bytes; notes: large-file: read by symbol/section/chunk, not whole
- `shared-ui/vendor/monaco/basic-languages/abap/abap.js` — 11 lines; 14986 bytes
- `shared-ui/vendor/monaco/basic-languages/apex/apex.js` — 11 lines; 4775 bytes
- `shared-ui/vendor/monaco/basic-languages/azcli/azcli.js` — 11 lines; 1673 bytes
- `shared-ui/vendor/monaco/basic-languages/bat/bat.js` — 11 lines; 2666 bytes
- `shared-ui/vendor/monaco/basic-languages/bicep/bicep.js` — 12 lines; 3361 bytes
- `shared-ui/vendor/monaco/basic-languages/cameligo/cameligo.js` — 11 lines; 3016 bytes
- `shared-ui/vendor/monaco/basic-languages/clojure/clojure.js` — 11 lines; 10472 bytes
- `shared-ui/vendor/monaco/basic-languages/coffee/coffee.js` — 11 lines; 4417 bytes
- `shared-ui/vendor/monaco/basic-languages/cpp/cpp.js` — 11 lines; 6121 bytes
- `shared-ui/vendor/monaco/basic-languages/csharp/csharp.js` — 11 lines; 5351 bytes
- `shared-ui/vendor/monaco/basic-languages/csp/csp.js` — 11 lines; 2240 bytes
- `shared-ui/vendor/monaco/basic-languages/css/css.js` — 13 lines; 5331 bytes
- `shared-ui/vendor/monaco/basic-languages/cypher/cypher.js` — 11 lines; 4212 bytes
- `shared-ui/vendor/monaco/basic-languages/dart/dart.js` — 11 lines; 5073 bytes
- `shared-ui/vendor/monaco/basic-languages/dockerfile/dockerfile.js` — 11 lines; 2704 bytes
- `shared-ui/vendor/monaco/basic-languages/ecl/ecl.js` — 11 lines; 6163 bytes
- `shared-ui/vendor/monaco/basic-languages/elixir/elixir.js` — 11 lines; 11084 bytes
- `shared-ui/vendor/monaco/basic-languages/flow9/flow9.js` — 11 lines; 2635 bytes
- `shared-ui/vendor/monaco/basic-languages/freemarker2/freemarker2.js` — 13 lines; 17149 bytes
- `shared-ui/vendor/monaco/basic-languages/fsharp/fsharp.js` — 11 lines; 3810 bytes
- `shared-ui/vendor/monaco/basic-languages/go/go.js` — 11 lines; 3476 bytes
- `shared-ui/vendor/monaco/basic-languages/graphql/graphql.js` — 11 lines; 3089 bytes
- `shared-ui/vendor/monaco/basic-languages/handlebars/handlebars.js` — 11 lines; 7827 bytes
- `shared-ui/vendor/monaco/basic-languages/hcl/hcl.js` — 11 lines; 4411 bytes
- `shared-ui/vendor/monaco/basic-languages/html/html.js` — 11 lines; 6055 bytes
- `shared-ui/vendor/monaco/basic-languages/ini/ini.js` — 11 lines; 1922 bytes
- `shared-ui/vendor/monaco/basic-languages/java/java.js` — 11 lines; 4044 bytes
- `shared-ui/vendor/monaco/basic-languages/javascript/javascript.js` — 11 lines; 7137 bytes
- `shared-ui/vendor/monaco/basic-languages/julia/julia.js` — 11 lines; 8052 bytes
- `shared-ui/vendor/monaco/basic-languages/kotlin/kotlin.js` — 11 lines; 4266 bytes
- `shared-ui/vendor/monaco/basic-languages/less/less.js` — 12 lines; 4721 bytes
- `shared-ui/vendor/monaco/basic-languages/lexon/lexon.js` — 11 lines; 3262 bytes
- `shared-ui/vendor/monaco/basic-languages/liquid/liquid.js` — 11 lines; 5005 bytes
- `shared-ui/vendor/monaco/basic-languages/lua/lua.js` — 11 lines; 2944 bytes
- `shared-ui/vendor/monaco/basic-languages/m3/m3.js` — 11 lines; 3636 bytes
- `shared-ui/vendor/monaco/basic-languages/markdown/markdown.js` — 11 lines; 4619 bytes
- `shared-ui/vendor/monaco/basic-languages/mdx/mdx.js` — 11 lines; 5916 bytes
- `shared-ui/vendor/monaco/basic-languages/mips/mips.js` — 11 lines; 3402 bytes
- `shared-ui/vendor/monaco/basic-languages/msdax/msdax.js` — 11 lines; 5737 bytes
- `shared-ui/vendor/monaco/basic-languages/mysql/mysql.js` — 11 lines; 12099 bytes
- `shared-ui/vendor/monaco/basic-languages/objective-c/objective-c.js` — 11 lines; 3239 bytes
- `shared-ui/vendor/monaco/basic-languages/pascal/pascal.js` — 11 lines; 3822 bytes
- `shared-ui/vendor/monaco/basic-languages/pascaligo/pascaligo.js` — 11 lines; 2833 bytes
- `shared-ui/vendor/monaco/basic-languages/perl/perl.js` — 11 lines; 9078 bytes
- `shared-ui/vendor/monaco/basic-languages/pgsql/pgsql.js` — 11 lines; 14289 bytes
- `shared-ui/vendor/monaco/basic-languages/php/php.js` — 11 lines; 8848 bytes
- `shared-ui/vendor/monaco/basic-languages/pla/pla.js` — 11 lines; 2504 bytes
- `shared-ui/vendor/monaco/basic-languages/postiats/postiats.js` — 11 lines; 8687 bytes
- `shared-ui/vendor/monaco/basic-languages/powerquery/powerquery.js` — 11 lines; 17774 bytes
- `shared-ui/vendor/monaco/basic-languages/powershell/powershell.js` — 11 lines; 4104 bytes
- `shared-ui/vendor/monaco/basic-languages/protobuf/protobuf.js` — 12 lines; 9877 bytes
- `shared-ui/vendor/monaco/basic-languages/pug/pug.js` — 11 lines; 5649 bytes
- `shared-ui/vendor/monaco/basic-languages/python/python.js` — 11 lines; 5239 bytes
- `shared-ui/vendor/monaco/basic-languages/qsharp/qsharp.js` — 11 lines; 4016 bytes
- `shared-ui/vendor/monaco/basic-languages/r/r.js` — 11 lines; 3948 bytes
- `shared-ui/vendor/monaco/basic-languages/razor/razor.js` — 11 lines; 9821 bytes
- `shared-ui/vendor/monaco/basic-languages/redis/redis.js` — 11 lines; 4381 bytes
- `shared-ui/vendor/monaco/basic-languages/redshift/redshift.js` — 11 lines; 12631 bytes
- `shared-ui/vendor/monaco/basic-languages/restructuredtext/restructuredtext.js` — 11 lines; 4740 bytes
- `shared-ui/vendor/monaco/basic-languages/ruby/ruby.js` — 11 lines; 9327 bytes
- `shared-ui/vendor/monaco/basic-languages/rust/rust.js` — 11 lines; 4983 bytes
- `shared-ui/vendor/monaco/basic-languages/sb/sb.js` — 11 lines; 2648 bytes
- `shared-ui/vendor/monaco/basic-languages/scala/scala.js` — 11 lines; 8143 bytes
- `shared-ui/vendor/monaco/basic-languages/scheme/scheme.js` — 11 lines; 2594 bytes
- `shared-ui/vendor/monaco/basic-languages/scss/scss.js` — 13 lines; 7232 bytes
- `shared-ui/vendor/monaco/basic-languages/shell/shell.js` — 11 lines; 3898 bytes
- `shared-ui/vendor/monaco/basic-languages/solidity/solidity.js` — 11 lines; 19428 bytes
- `shared-ui/vendor/monaco/basic-languages/sophia/sophia.js` — 11 lines; 3591 bytes
- `shared-ui/vendor/monaco/basic-languages/sparql/sparql.js` — 11 lines; 3379 bytes
- `shared-ui/vendor/monaco/basic-languages/sql/sql.js` — 11 lines; 11118 bytes
- `shared-ui/vendor/monaco/basic-languages/st/st.js` — 11 lines; 8222 bytes
- `shared-ui/vendor/monaco/basic-languages/swift/swift.js` — 14 lines; 5997 bytes
- `shared-ui/vendor/monaco/basic-languages/systemverilog/systemverilog.js` — 11 lines; 8444 bytes
- `shared-ui/vendor/monaco/basic-languages/tcl/tcl.js` — 11 lines; 4392 bytes
- `shared-ui/vendor/monaco/basic-languages/twig/twig.js` — 11 lines; 6796 bytes
- `shared-ui/vendor/monaco/basic-languages/typescript/typescript.js` — 11 lines; 6460 bytes
- `shared-ui/vendor/monaco/basic-languages/typespec/typespec.js` — 11 lines; 3627 bytes
- `shared-ui/vendor/monaco/basic-languages/vb/vb.js` — 11 lines; 6610 bytes
- `shared-ui/vendor/monaco/basic-languages/wgsl/wgsl.js` — 308 lines; 8146 bytes
- `shared-ui/vendor/monaco/basic-languages/xml/xml.js` — 11 lines; 3452 bytes
- `shared-ui/vendor/monaco/basic-languages/yaml/yaml.js` — 11 lines; 5056 bytes
- `shared-ui/vendor/monaco/editor/editor.main.css` — 8 lines; 131858 bytes; notes: large-file: read by symbol/section/chunk, not whole
- `shared-ui/vendor/monaco/editor/editor.main.js` — 71 lines; 3766654 bytes; notes: large-file: read by symbol/section/chunk, not whole
- `shared-ui/vendor/monaco/loader.js` — 11 lines; 30051 bytes

## other

- `requirements-dev.txt` — 3 lines; 35 bytes
- `requirements.txt` — 6 lines; 36 bytes
- `scripts/deploy_live.sh` — 97 lines; 3191 bytes; notes: database-related
- `scripts/install_hooks.sh` — 18 lines; 552 bytes
- `scripts/sandbox/Dockerfile` — 17 lines; 850 bytes
- `scripts/verify_dev.sh` — 167 lines; 5555 bytes
- `shared-ui/vendor/monaco/LICENSE.monaco.txt` — 22 lines; 1098 bytes

## python/module

- `app/__init__.py` — 0 lines; 0 bytes
- `app/context_packet.py` — 292 lines; 11866 bytes; symbols: def _context_meter_payload, def _context_packet_payload, def _section, def _short, def _identity_context, def _project_context, def _memory_context, def _team_context, def _goals_context, def _daily_context, def _recent_messages_context, def _recent_runs_context
- `app/git_tools.py` — 231 lines; 8669 bytes; symbols: def _git_head_commit, def _git_status_summary, def _run_scoped_changed_files, def _repo_diff_payload, def _undo_run_patch
- `app/payloads.py` — 325 lines; 13434 bytes; symbols: def _metadata_dict, def _everyday_item_to_dict, def _project_goal_to_dict, def _daily_plan_item_to_dict, def _daily_plan_payload, def _everyday_payload, def _telegram_inbox_to_dict, def _telegram_outbox_to_dict, def _telegram_sync_payload, def _memory_item_to_dict, def _team_workflow_step_to_dict, def _team_workflow_to_dict
- `app/runtime_bridge.py` — 1241 lines; 48936 bytes; symbols: def _register_active_process, def runtime_process_pid, def _pid_alive, def _unregister_active_process, def _kill_process_group, def stop_run_process, def _record_run_event, def _seconds_from_now_iso, def _matched_token_pattern, def _is_token_exhaustion_error, def _run_source_root, def _get_token_refresh_seconds; notes: database-related
- `app/schemas.py` — 435 lines; 15375 bytes; symbols: def _not_blank, class MessageCreate, class ChatCreate, class ProjectCreate, class ProjectOpen, class ProjectSourceRootUpdate, class ProjectContextUpdate, class GoalVisionCreate, class GoalVisionUpdate, class SettingsUpdate, class ProjectGoalCreate, class ProjectGoalUpdate
- `app/source_sandbox.py` — 272 lines; 12286 bytes; symbols: def _validate_source_root, def _source_root_runtime_command, def _source_root_profile_config_path, def _set_profile_terminal_config_values, def _restore_profile_config, def heal_source_root_sandbox_profile, def sandbox_ready_with_heal, def _source_root_terminal_config, def _source_root_sandbox_is_ready, def _validate_run_artifact_root, def _source_root_sandbox_environment
- `app/sse.py` — 97 lines; 3286 bytes; symbols: class SSEBroadcaster
- `app/terminal_session.py` — 286 lines; 10166 bytes; symbols: class TerminalSession, class TerminalSessionManager
- `app/workspace.py` — 1077 lines; 49525 bytes; symbols: def bootstrap_workspace, def ensure_file, def workspace_tree, def create_project_workspace, def render_recent_run_summaries, def render_chat_history, def _trim_to_budget, def create_run_artifacts, def _stem_hits, def _normalise_words, def classify_context_tier, def project_docs_fallback_root
- `scripts/backfill_tool_harvest.py` — 165 lines; 5989 bytes; symbols: def _tool_count, def _has_summary, def _stdout_for, def main
- `scripts/backup_sqlite_db.py` — 67 lines; 2128 bytes; symbols: def backup_database, def main; notes: database-related
- `scripts/build_app_js.py` — 68 lines; 2123 bytes; symbols: def concatenated_text, def main
- `scripts/demo_symbol_index_savings.py` — 116 lines; 3958 bytes; symbols: def main; notes: database-related
- `scripts/diagnose_symbol_index.py` — 138 lines; 4889 bytes; symbols: def main; notes: database-related
- `scripts/generate_code_index.py` — 171 lines; 6552 bytes; symbols: def js_symbol_name, def python_symbols, def js_symbols, def collect, def render, def main
- `scripts/helm_doc_refresh.py` — 274 lines; 10630 bytes; symbols: def file_hash, def normalized_content_hash, def run, def regenerate_code_index, def regenerate_project_index, def sync_bob_share, def sync_roadmap_state, def check_roadmap_staleness, def main
- `scripts/helm_snapshot.py` — 123 lines; 4487 bytes; symbols: def safe_label, def sha256, def should_skip, def copy_path, def source_relative, def create_snapshot, def main
- `scripts/measure_symbol_index.py` — 156 lines; 5256 bytes; symbols: def chars, def main; notes: database-related
- `scripts/repair_fabricated_summaries.py` — 144 lines; 5501 bytes; symbols: def _has_runtime_started, def _tool_count, def main; notes: database-related
- `scripts/sweep_symbol_index.py` — 157 lines; 5629 bytes; symbols: def chars, def collect_lookups, def evaluate, def main; notes: database-related
- `scripts/sync_shared_ui.py` — 83 lines; 2711 bytes; symbols: def require_roots, def copy_files, def check_files, def main
- `scripts/verify_dev_http.py` — 81 lines; 2861 bytes; symbols: class RejectRedirectHandler, def validate_base_url, def open_get, def verify, def main

## tests

- `scripts/test.sh` — 7 lines; 173 bytes
- `test-diff.txt` — 1 lines; 21 bytes
- `tests/conftest.py` — 94 lines; 3658 bytes; symbols: def make_client, def wait_for_run_status, def _any_project, def _make_runtime_state_db; tables: messages, sessions; notes: database-related, calls API endpoints
- `tests/test_api_auto_summary.py` — 169 lines; 7869 bytes; symbols: def test_summary_generated_automatically_on_runtime_success, def test_auto_summary_is_idempotent_and_does_not_clobber_manual, def test_no_auto_summary_on_failed_run, def test_no_auto_summary_when_runtime_never_started, def test_auto_summary_changes_omits_files_without_a_run_baseline, def test_auto_summary_extracts_test_results; notes: calls API endpoints
- `tests/test_api_context_packet.py` — 140 lines; 6296 bytes; symbols: def test_context_packet_minimal_chat_has_deterministic_sections, def test_context_packet_includes_goal_hierarchy_and_daily_focus, def test_context_packet_includes_recent_messages_runs_and_excludes_artifact_contents, def test_context_packet_respects_max_chars_and_invalid_chat_returns_404, def test_context_packet_include_flags_and_invalid_date; notes: calls API endpoints
- `tests/test_api_delete_browse.py` — 240 lines; 8944 bytes; symbols: def test_delete_chat_removes_chat_and_messages, def test_delete_project_cascades_to_all_chats, def test_browse_lists_subdirectories, def test_browse_blocks_paths_outside_home, def test_browse_allows_home_path_behind_symlink, def test_browse_rejects_symlink_escape, def test_open_existing_folder_registers_project, def test_open_existing_folder_defaults_name_to_dir_name, def test_open_existing_folder_rejects_nonexistent_path, def test_open_existing_folder_rejects_path_outside_home, def test_open_existing_folder_rejects_home_directory, def test_open_existing_folder_rejects_symlink_escape; notes: calls API endpoints
- `tests/test_api_everyday.py` — 80 lines; 3062 bytes; symbols: def test_everyday_workspace_starts_empty_and_exposes_next_action, def test_can_quick_capture_today_item_and_complete_it, def test_everyday_item_can_be_project_linked_without_becoming_project_task, def test_everyday_rejects_unknown_bucket_and_missing_item; notes: calls API endpoints
- `tests/test_api_goals.py` — 159 lines; 6853 bytes; symbols: def test_m10_can_create_goal_vision_and_hierarchical_project_goals, def test_m10_daily_plan_can_link_everyday_item_to_goal, def test_m10_rejects_goal_parent_from_other_project, def test_m10_rejects_blank_titles_and_invalid_daily_plan_date, def test_m10_patch_nulls_do_not_return_500, def test_m10_rejects_indirect_goal_parent_cycle; notes: calls API endpoints
- `tests/test_api_memory.py` — 90 lines; 3807 bytes; symbols: def test_memory_items_can_be_created_listed_and_added_to_context_packet, def test_memory_rejects_invalid_scope_blank_content_and_cross_project_chat, def test_memory_update_rejects_cross_project_link_after_partial_patch; notes: calls API endpoints
- `tests/test_api_project_workspace.py` — 120 lines; 6024 bytes; symbols: def test_project_workspace_returns_context_sections_and_project_run_history, def test_can_update_project_context_file, def test_project_goals_tasks_notes_files_and_stage_defaults_are_scoped, def test_project_file_path_traversal_is_blocked, def test_run_creation_uses_chat_project_mode_and_includes_project_context, def test_seeded_project_workspace_context_paths_are_under_workspace_root; notes: calls API endpoints
- `tests/test_api_projects.py` — 382 lines; 16924 bytes; symbols: def test_can_create_new_chat_inside_project, def test_can_create_project_with_workspace_folder_for_mode, def test_create_project_ignores_client_supplied_root_path, def test_init_db_adds_source_root_to_existing_projects_table, def test_project_source_root_persists_separately_and_drives_workspace_tree, def test_source_root_rejects_unallowlisted_and_traversal_paths, def test_workspace_tree_hides_symlinks_that_escape_source_root, def test_workspace_tree_rejects_traversal_segments_inside_source_root, def test_source_root_project_runtime_is_blocked_without_verified_sandbox, def test_source_root_runtime_receives_scoped_docker_mounts, def test_source_root_cannot_change_while_runtime_is_active, def test_create_chat_uses_project_mode_even_if_client_sends_other_mode; tables: projects; notes: calls API endpoints
- `tests/test_api_run_stages.py` — 211 lines; 10032 bytes; symbols: def test_run_creation_initializes_stage_workflow, def test_advance_stage_moves_forward_and_records_events, def test_advance_stage_can_finalize_run, def test_rerun_stage_resets_current_stage, def test_approve_review_stage_moves_to_final_output, def test_runtime_start_without_confirmation_runs_immediately, def test_runtime_start_accepts_long_helm_timeout_for_complex_tasks, def test_approval_endpoints_are_removed, def test_chat_run_loop_persists_user_message_starts_runtime_and_saves_reply, def test_chat_context_meter_returns_real_counts; notes: calls API endpoints
- `tests/test_api_run_summaries.py` — 136 lines; 5981 bytes; symbols: def test_create_run_summary_requires_valid_run, def test_create_run_summary_persists_and_returns, def test_get_run_summary_returns_404_when_missing, def test_get_run_summary_returns_created_summary, def test_update_run_summary_replaces_existing, def test_project_workspace_includes_run_summaries, def test_list_project_run_summaries, def test_run_summaries_appear_in_context_packet; notes: calls API endpoints
- `tests/test_api_runs_artifacts.py` — 528 lines; 26282 bytes; symbols: def test_start_run_creates_initial_events_and_artifacts, def test_run_creation_loads_workflow_governance_into_input_contract_and_events, def test_run_creation_injects_hybrid_retrieved_chunks_and_events, def test_hybrid_retrieval_allows_helm_live_root_fallback, def test_retrieved_context_uses_safe_markdown_fences_for_embedded_code_blocks, def test_run_creation_truncates_large_context_map_doc_in_input_and_events, def test_run_creation_truncates_large_workflow_policy_in_input, def test_run_creation_loads_runtime_contracts_into_input_and_events, def test_latest_run_endpoint_returns_null_then_latest_run, def test_message_then_run_creation_path_for_chat, def test_can_read_and_update_run_artifact, def test_artifact_updates_create_readable_versions; notes: calls API endpoints
- `tests/test_api_runtime_bridge.py` — 267 lines; 13410 bytes; symbols: def test_default_runtime_command_uses_helmdev_profile_alias, def test_helmdev_runtime_env_override_gets_required_tools, def test_helmdev_explicit_toolset_overrides_are_preserved, def test_helmdev_toolset_flags_append_when_query_flag_is_missing, def test_runtime_command_env_override_still_takes_precedence, def test_runtime_bridge_dispatches_input_path_launcher_to_runtime_command, def test_runtime_bridge_runs_configured_command_and_writes_output_artifact, def test_runtime_bridge_ingests_real_tool_activity_events, def test_runtime_bridge_appends_plain_assistant_message_to_chat, def test_runtime_bridge_does_not_append_duplicate_assistant_message_on_second_start, def test_runtime_bridge_records_failure_and_keeps_audit_log, def test_token_refresh_status_default_not_waiting; notes: calls API endpoints
- `tests/test_api_runtime_telemetry.py` — 277 lines; 11872 bytes; symbols: def test_runtime_tool_events_are_harvested_from_agent_state_db, def test_runtime_tool_event_harvest_is_idempotent, def test_runtime_tool_harvest_ignores_unrelated_sessions, def test_run_live_progress_streams_partial_stdout_and_tool_counts, def test_run_live_progress_returns_404_for_unknown_run, def test_run_diff_returns_repo_changes_with_stat_and_patch, def test_workspace_tree_lists_entries_with_bounded_depth, def test_workspace_tree_rejects_path_traversal, def test_runtime_process_tees_stdout_to_log_during_execution, def test_runtime_process_survives_large_stderr_without_deadlock, def test_runtime_process_timeout_fires_on_slow_child, def test_tool_call_summary_redacts_sensitive_values; notes: database-related, calls API endpoints
- `tests/test_api_source_root_git.py` — 170 lines; 7520 bytes; symbols: def test_run_diff_declares_repo_wide_scope, def test_run_diff_returns_per_file_patches, def test_run_undo_rejects_project_without_source_root, def test_run_diff_and_base_commit_use_project_source_root, def test_run_input_retrieves_maps_and_chunks_from_project_source_root, def test_runtime_launcher_prompt_describes_cwd_honestly, def test_runtime_finalize_records_syntax_check_event; notes: calls API endpoints
- `tests/test_api_state_settings.py` — 83 lines; 3244 bytes; symbols: def test_state_returns_helm_only_seeded_project_and_modes, def test_mock_seed_cleanup_preserves_projects_with_user_data, def test_state_can_filter_projects_by_mode, def test_settings_expose_and_persist_appearance_theme; notes: calls API endpoints
- `tests/test_api_static_ui.py` — 177 lines; 6969 bytes; symbols: def test_health_returns_ok, def test_index_serves_shared_helm_ui, def test_shared_ui_split_css_and_js_are_served, def test_agent_console_has_separate_tools_and_actions_tabs, def test_shared_ui_assets_are_served, def test_agent_console_m26_uses_activity_tabs_and_single_progress_panel, def test_team_workflow_rejects_invalid_role_status_and_cross_project_links, def test_helm_ui_removes_today_workspace_and_agent_status_strip, def test_project_delete_confirmation_explains_helm_data_loss_and_keeps_files; notes: calls API endpoints
- `tests/test_api_team_spawn.py` — 56 lines; 2558 bytes; symbols: def test_team_workflow_spawn_status_default_is_none, def test_team_workflow_spawn_rejects_non_executor_role, def test_team_workflow_spawn_requires_active_run; notes: calls API endpoints
- `tests/test_api_telegram.py` — 207 lines; 9194 bytes; symbols: def test_telegram_inbox_local_capture_creates_everyday_item_without_external_send, def test_telegram_outbox_drafts_are_local_only_and_editable, def test_run_telegram_report_creates_report_message_and_outbox_draft, def test_telegram_sync_rejects_blank_null_duplicate_and_repeat_capture_edges, def test_telegram_sync_exposes_practical_autonomy_read_status_and_blocks_send, def test_telegram_state_sync_script_allows_only_configured_user_and_dedupes; tables: messages, sessions; notes: database-related, calls API endpoints
- `tests/test_api_workflows.py` — 182 lines; 8586 bytes; symbols: def test_team_workflow_can_create_steps_advance_and_appear_in_context, def test_team_workflow_template_initializes_m14_roles_and_verification_boundary, def test_team_workflow_steps_track_agent_task_execution_bridge; notes: calls API endpoints
- `tests/test_app_js_fresh.py` — 28 lines; 1100 bytes; symbols: def test_generated_app_js_matches_ui_sources, def test_ui_dir_ships_every_ordered_module_and_no_strays
- `tests/test_code_index.py` — 205 lines; 8566 bytes; symbols: def test_code_index_exists_and_is_current, def test_code_index_reports_accurate_line_counts, def test_code_index_line_numbers_resolve_to_the_symbol, def test_index_covers_the_files_that_drove_the_grep_cost, def test_generator_is_idempotent, def test_no_test_writes_the_committed_index, def test_precommit_hook_is_version_controlled_and_executable, def test_precommit_hook_regenerates_and_stages_the_index
- `tests/test_context_tiers.py` — 279 lines; 12716 bytes; symbols: class TestTierClassification, class TestTierBudgets, class TestAdaptiveInputRendering, class TestTierApiAndLogging, class TestSlovakInflectionAndFalsePositives, class TestAutoSummarySecretHygiene, class TestTunedAgainstRealPromptHistory; notes: calls API endpoints
- `tests/test_dev_prod_split.py` — 225 lines; 9017 bytes; symbols: def _env, def _directive, def test_shared_ui_root_is_configurable, def test_shared_ui_root_env_override_is_honoured, def test_live_unit_does_not_serve_the_development_repo, def test_live_database_lives_outside_every_git_checkout, def test_dev_and_live_do_not_share_state, def test_deploy_script_exists_and_is_not_a_plain_file_copy, def test_deploy_script_refuses_a_dirty_tree_and_backs_up_the_db, def test_deploy_script_uses_expanded_home_paths, def test_deploy_script_fetches_current_dev_and_refuses_dirty_live, def test_health_reports_which_environment_it_is; notes: database-related
- `tests/test_doc_refresh.py` — 263 lines; 10669 bytes; symbols: def run_script, def make_refresh_fixture, def test_dry_run_does_not_modify_files, def test_dry_run_reports_drift_without_writing, def test_dry_run_ignores_generated_timestamp_only, def test_normalized_content_hash_ignores_json_generated_at, def test_apply_does_not_rewrite_timestamp_only_indexes, def test_apply_regenerates_only_fixture_docs_and_mirrors, def test_roadmap_staleness_detection, def test_roadmap_sync_replaces_every_state_marker, def test_apply_propagates_code_index_generator_failure, def test_all_doc_outputs_exist
- `tests/test_file_save.py` — 84 lines; 3080 bytes; symbols: def _project, def test_save_writes_file_and_returns_new_mtime, def test_stale_base_mtime_is_409, def test_rejects_traversal_and_binary_size, def test_missing_file_is_404, def test_content_must_be_string; notes: calls API endpoints
- `tests/test_file_search.py` — 61 lines; 2165 bytes; symbols: def _project, def test_finds_literal_matches_with_line_numbers, def test_no_match_returns_empty_list, def test_empty_query_is_400, def test_limit_is_capped; notes: calls API endpoints
- `tests/test_file_tree_ops.py` — 95 lines; 3641 bytes; symbols: def _setup, def test_create_file_and_dir, def test_delete_file_and_recursive_dir, def test_guards_traversal_absolute_dotgit_missing, def test_symlink_escape_is_400; notes: calls API endpoints
- `tests/test_file_viewer.py` — 94 lines; 3196 bytes; symbols: def _project, def test_reads_text_file_from_source_root, def test_rejects_parent_traversal, def test_rejects_absolute_path, def test_rejects_symlink_escape, def test_rejects_binary_and_missing, def test_rejects_file_over_one_mb; notes: calls API endpoints
- `tests/test_git_actions.py` — 90 lines; 3619 bytes; symbols: def _repo_with_remote, def _project, def test_commit_push_sends_changes_to_remote, def test_commit_push_requires_message_and_changes, def test_restore_reverts_tracked_but_keeps_untracked, def test_unknown_action_is_400; notes: calls API endpoints
- `tests/test_git_status_chip.py` — 65 lines; 2392 bytes; symbols: def _project, def _git, def test_reports_branch_and_dirty_counts, def test_clean_repo_reports_not_dirty, def test_non_repo_root_is_unavailable; notes: calls API endpoints
- `tests/test_helm_snapshot.py` — 22 lines; 728 bytes; symbols: def test_snapshot_includes_roadmap_scripts_and_tracked_ui_source, def test_snapshot_manifest_labels_use_current_helm_roots
- `tests/test_plan_checklist.py` — 70 lines; 3214 bytes; symbols: def test_console_has_plan_checklist_renderer, def test_markdown_checkbox_parser_only_takes_checkbox_lines, def test_index_holder_and_css_exist, def test_seeded_plan_md_is_a_checkbox_template, def test_seeded_plan_renders_and_ignores_prose
- `tests/test_revert_file.py` — 59 lines; 2573 bytes; symbols: def _setup, def test_reverts_only_the_named_file, def test_untracked_file_is_409, def test_traversal_is_400; notes: calls API endpoints
- `tests/test_review_gate_evidence.py` — 160 lines; 6784 bytes; symbols: def _git, def _repo, class TestFailureDetailsEvidence, class TestAttentionDetailsApi; notes: calls API endpoints
- `tests/test_run27_regressions.py` — 117 lines; 5322 bytes; symbols: class TestLivePollingBodyExists, class TestRetrievalServesSourcesNotBundle, class TestPidFallbackForStop; notes: calls API endpoints
- `tests/test_run_continuity.py` — 71 lines; 2893 bytes; symbols: def test_followup_run_input_includes_bounded_chat_transcript, def test_transcript_is_dropped_from_xs_tier, def test_first_turn_has_no_transcript_section; notes: calls API endpoints
- `tests/test_run_lifecycle.py` — 100 lines; 4785 bytes; symbols: def _run_to_completion, class TestGreenRunsSelfComplete, class TestSafetyGate, class TestStuckRunRecovery; notes: calls API endpoints
- `tests/test_run_usage_cost.py` — 105 lines; 4559 bytes; symbols: def _state_db, def test_run_usage_reads_token_counts_from_matching_session, def test_run_usage_reports_cost_when_priced, def test_run_usage_is_fail_soft, def test_run_usage_never_returns_someone_elses_session, def test_stages_endpoint_exposes_usage, def test_completion_card_renders_usage_row_and_css_exists; tables: sessions; notes: database-related
- `tests/test_runtime_model.py` — 30 lines; 1299 bytes; symbols: def test_returns_model_and_provider, def test_missing_config_is_fail_soft, def test_empty_model_is_unavailable; notes: calls API endpoints
- `tests/test_sandbox_heal.py` — 139 lines; 4983 bytes; symbols: def _write_profile, def test_heal_detects_run_pollution, def test_heal_is_a_noop_on_a_clean_profile, def test_heal_respects_user_configured_non_run_cwd, def test_sandbox_ready_with_heal_repairs_then_passes, def test_sse_stream_module_imports_asyncio, def test_real_sandbox_profile_is_run_clean
- `tests/test_shared_ui_static.py` — 363 lines; 16463 bytes; symbols: def test_sidebar_folder_tree_is_live_not_hardcoded, def test_sidebar_folder_tree_renders_and_expands_from_api, def test_duplicate_map_tab_tree_removed, def test_quest_tab_uses_theme_variables_for_shell_and_rows, def test_chat_slash_commands_are_handled_client_side_before_runtime, def test_agent_console_has_progress_and_diff_tabs, def test_map_tab_has_no_duplicate_file_tree, def test_app_js_wires_progress_diff_and_tree, def test_m16_panels_have_styles, def test_tier_badge_present_in_ui, def test_tier_badge_styled, def test_tier_preview_and_override_wired; notes: calls API endpoints
- `tests/test_sqlite_backup.py` — 27 lines; 996 bytes; symbols: def test_online_backup_contains_committed_wal_rows; tables: records; notes: database-related
- `tests/test_sse.py` — 96 lines; 2837 bytes; symbols: async def test_broadcaster_register_unregister, async def test_broadcast_delivers_to_client, async def test_broadcast_to_multiple_clients, async def test_slow_client_is_dropped, def test_broadcast_sync_no_loop, class TestSSEEndpoint
- `tests/test_stop_service_safety.py` — 52 lines; 2137 bytes; symbols: def test_runtime_popen_starts_its_own_session, def test_kill_process_group_refuses_own_group, def test_stop_signal_paths_never_broad_killpg
- `tests/test_symbol_index.py` — 320 lines; 12947 bytes; symbols: def _make_repo, def test_symbol_lookup_finds_python_symbol_with_line_number, def test_symbol_lookup_finds_js_symbol, def test_symbol_lookup_is_bounded, def test_symbol_lookup_returns_nothing_for_unrelated_prompt, def test_render_symbol_index_gives_actionable_read_instruction, def test_render_symbol_index_empty_is_empty_string, def test_partial_word_match_does_not_emit_symbols, def test_exact_symbol_mention_still_matches, def test_scores_are_exact_match_strength, def test_prompt_naming_no_real_symbol_costs_nothing, def test_local_variables_are_not_indexed_as_symbols
- `tests/test_sync_shared_ui.py` — 71 lines; 2659 bytes; symbols: def test_sync_shared_ui_push_pull_and_check, def test_sync_shared_ui_missing_source_fails, def test_chat_renderer_does_not_limit_history_to_last_four_messages
- `tests/test_terminal_panel.py` — 105 lines; 4889 bytes; symbols: def _run, class TestTerminalEndpoint, class TestTerminalUiWiring; notes: calls API endpoints
- `tests/test_terminal_sessions.py` — 101 lines; 3752 bytes; symbols: def _project_with_source_root, def test_terminal_is_blocked_without_source_root, def test_terminal_is_blocked_until_sandbox_verified, def test_session_runs_commands_and_snapshots_output, def test_stop_unknown_session_is_404, def test_manager_ring_buffer_drops_oldest_bytes; notes: calls API endpoints
- `tests/test_tool_harvest_fix.py` — 145 lines; 7275 bytes; symbols: def _make_realistic_state_db, def _tool_events, class TestRoleToolRowsAreHarvested, class TestBackfillDryRunSafety; tables: messages, sessions; notes: database-related, calls API endpoints
- `tests/test_ui_index_truth.py` — 62 lines; 2622 bytes; symbols: def _ui_sources, def test_ui_index_exists, def test_ui_index_function_symbols_exist, def test_ui_index_does_not_point_at_generated_bundle, def test_ui_index_module_map_covers_every_ui_file
- `tests/test_undo_binary.py` — 56 lines; 1930 bytes; symbols: def _git, def _init_repo, def test_undo_reverts_binary_and_text_changes, def test_undo_without_changes_reports_failure_not_crash
- `tests/test_undo_safety_guard.py` — 45 lines; 2096 bytes; symbols: def test_undo_refused_when_commits_landed_after_run; notes: calls API endpoints
- `tests/test_verify_dev_http.py` — 45 lines; 1331 bytes; symbols: def test_http_get_rejects_redirect_without_contacting_target, def test_smoke_base_url_rejects_non_dev_origin
- `tests/test_verify_dev_script.py` — 62 lines; 1956 bytes; symbols: def test_preflight_only_writes_compact_report_under_configured_scratch, def test_http_smoke_is_pinned_to_local_dev_port, def test_help_lists_read_only_optional_http_smoke
