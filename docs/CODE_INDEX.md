# Code Index (generated)

**Do not hand-edit.** Regenerate with `python3 scripts/generate_code_index.py`.

Every symbol below carries its line span, so you can read it directly:

```
read_file(path, offset=<line>, limit=<span>)
```

Use this instead of `grep`/`sed -n` to locate code. Only files with
400+ lines are indexed -- smaller files are cheap to read whole.

## `app/db.py` — 460 lines

- `connect` — def, line 12, span 5
- `row_to_dict` — def, line 19, span 2
- `_ensure_column` — def, line 23, span 4
- `_rename_legacy_bob_workspace_project` — def, line 29, span 9
- `_delete_project_if_seed_empty` — def, line 40, span 24
- `init_db` — def, line 66, span 341
- `create_or_update_run_summary` — def, line 412, span 31
- `get_run_summary` — def, line 445, span 3
- `list_run_summaries_by_project` — def, line 450, span 11

## `app/main.py` — 488 lines

- `_runtime_command` — def, line 246, span 29
- `create_app` — def, line 277, span 70
- `get_conn` — def, line 331, span 2
- `_start_token_refresh_monitor` — def, line 335, span 10
- `_require_chat` — def, line 349, span 5
- `_normalize_project_roots` — def, line 356, span 16
- `_token_refresh_monitor` — def, line 374, span 9
- `_process_token_refresh_waiters` — def, line 385, span 39
- `_workspace_entries` — def, line 437, span 49
- `walk` — def, line 442, span 41

## `app/runtime_bridge.py` — 1,095 lines

- `_register_active_process` — def, line 42, span 3
- `_unregister_active_process` — def, line 47, span 3
- `_kill_process_group` — def, line 52, span 10
- `stop_run_process` — def, line 64, span 44
- `_record_run_event` — def, line 178, span 7
- `_seconds_from_now_iso` — def, line 187, span 3
- `_matched_token_pattern` — def, line 192, span 8
- `_is_token_exhaustion_error` — def, line 202, span 8
- `_run_source_root` — def, line 212, span 12
- `_get_token_refresh_seconds` — def, line 226, span 8
- `_runtime_state_db_path` — def, line 236, span 15
- `_tool_call_summary` — def, line 253, span 20
- `_scrub_secrets` — def, line 275, span 19
- `_start_runtime_bridge_background` — def, line 296, span 66
- `_run_runtime_bridge_worker` — def, line 364, span 25
- `_runtime_launcher_prompt` — def, line 391, span 28
- `_execute_runtime_process` — def, line 421, span 178
- `_drain_stderr` — def, line 513, span 11
- `_on_deadline` — def, line 530, span 10
- `_extract_test_results` — def, line 601, span 9
- `_summarise_runtime_stdout` — def, line 612, span 10
- `_auto_run_summary` — def, line 624, span 80
- `_assess_run_completion` — def, line 706, span 30
- `_finalize_runtime_bridge` — def, line 738, span 139
- `_plain_assistant_message` — def, line 879, span 5
- `_ingest_runtime_events` — def, line 886, span 33
- `_harvest_runtime_tool_events` — def, line 921, span 129
- `_python_syntax_check` — def, line 1052, span 21
- `_write_runtime_output` — def, line 1075, span 21

## `app/schemas.py` — 434 lines

- `_not_blank` — def, line 9, span 5
- `MessageCreate` — class, line 16, span 3
- `ChatCreate` — class, line 21, span 3
- `ProjectCreate` — class, line 26, span 4
- `ProjectOpen` — class, line 32, span 5
- `ProjectSourceRootUpdate` — class, line 39, span 2
- `ProjectContextUpdate` — class, line 43, span 2
- `GoalVisionCreate` — class, line 47, span 9
- `title_must_not_be_blank` — def, line 54, span 2
- `GoalVisionUpdate` — class, line 58, span 9
- `title_must_not_be_blank` — def, line 65, span 2
- `SettingsUpdate` — class, line 69, span 3
- `ProjectGoalCreate` — class, line 74, span 13
- `title_must_not_be_blank` — def, line 85, span 2
- `ProjectGoalUpdate` — class, line 89, span 13
- `title_must_not_be_blank` — def, line 100, span 2
- `DailyPlanUpdate` — class, line 104, span 3
- `DailyPlanItemCreate` — class, line 109, span 11
- `title_must_not_be_blank` — def, line 118, span 2
- `DailyPlanItemUpdate` — class, line 122, span 11
- `title_must_not_be_blank` — def, line 131, span 2
- `ProjectTaskCreate` — class, line 135, span 6
- `ProjectTaskUpdate` — class, line 143, span 6
- `ProjectNoteCreate` — class, line 151, span 3
- `ProjectFileCreate` — class, line 156, span 5
- `ProjectStageDefaultUpsert` — class, line 163, span 3
- `EverydayItemCreate` — class, line 168, span 15
- `title_must_not_be_blank` — def, line 181, span 2
- `EverydayItemUpdate` — class, line 185, span 17
- `title_must_not_be_blank` — def, line 198, span 4
- `TelegramInboxCreate` — class, line 206, span 15
- `content_must_not_be_blank` — def, line 219, span 2
- `TelegramInboxUpdate` — class, line 223, span 3
- `TelegramCaptureRequest` — class, line 228, span 4
- `TelegramOutboxCreate` — class, line 234, span 15
- `content_must_not_be_blank` — def, line 247, span 2
- `TelegramOutboxUpdate` — class, line 251, span 9
- `content_must_not_be_blank` — def, line 258, span 2
- `TelegramRunReportCreate` — class, line 262, span 5
- `TelegramSyncSettingsUpdate` — class, line 269, span 3
- `MemoryItemCreate` — class, line 274, span 14
- `content_must_not_be_blank` — def, line 286, span 2
- `MemoryItemUpdate` — class, line 290, span 15
- `content_must_not_be_blank` — def, line 303, span 2
- `TeamWorkflowCreate` — class, line 307, span 11
- `title_must_not_be_blank` — def, line 316, span 2
- `TeamWorkflowStepCreate` — class, line 320, span 15
- `title_must_not_be_blank` — def, line 333, span 2
- `TeamWorkflowStepUpdate` — class, line 337, span 17
- `title_must_not_be_blank` — def, line 352, span 2
- `TeamWorkflowStepSpawn` — class, line 356, span 3
- `TeamWorkflowTemplateCreate` — class, line 361, span 8
- `title_must_not_be_blank` — def, line 367, span 2
- `RunCreate` — class, line 371, span 5
- `ChatRunCreate` — class, line 378, span 7
- `ContextClassifyRequest` — class, line 387, span 3
- `ArtifactUpdate` — class, line 392, span 2
- `RerunStageRequest` — class, line 396, span 3
- `StageAdvanceRequest` — class, line 401, span 2
- `RuntimeStartRequest` — class, line 405, span 3
- `RunSummaryCreate` — class, line 410, span 5
- `RunSummaryResponse` — class, line 417, span 9
- `RunTokenRefreshResponse` — class, line 428, span 7

## `app/workspace.py` — 1,052 lines

- `bootstrap_workspace` — def, line 47, span 11
- `ensure_file` — def, line 60, span 4
- `workspace_tree` — def, line 66, span 7
- `create_project_workspace` — def, line 75, span 15
- `render_recent_run_summaries` — def, line 92, span 25
- `render_chat_history` — def, line 119, span 21
- `_trim_to_budget` — def, line 142, span 10
- `create_run_artifacts` — def, line 154, span 124
- `_stem_hits` — def, line 333, span 9
- `_normalise_words` — def, line 355, span 2
- `classify_context_tier` — def, line 359, span 74
- `project_docs_fallback_root` — def, line 473, span 2
- `load_workflow_policies` — def, line 477, span 15
- `load_project_map_docs` — def, line 494, span 32
- `render_context_navigation` — def, line 528, span 20
- `_retrieval_roots` — def, line 550, span 13
- `_query_terms` — def, line 565, span 11
- `_chunk_anchor` — def, line 578, span 10
- `_file_chunks` — def, line 590, span 29
- `_score_chunk` — def, line 621, span 16
- `discover_symbol_index_paths` — def, line 653, span 31
- `_js_symbol_name` — def, line 705, span 8
- `load_symbol_index` — def, line 735, span 69
- `render_symbol_index` — def, line 806, span 20
- `load_retrieved_context_chunks` — def, line 828, span 34
- `_markdown_fence` — def, line 864, span 3
- `render_retrieved_context` — def, line 869, span 23
- `render_workflow_policies` — def, line 894, span 8
- `render_run_contract` — def, line 904, span 14
- `runtime_contract_paths` — def, line 920, span 5
- `load_runtime_contracts` — def, line 927, span 14
- `render_runtime_contracts` — def, line 943, span 8
- `list_artifacts` — def, line 953, span 7
- `save_artifact_version` — def, line 962, span 13
- `list_artifact_versions` — def, line 977, span 5
- `resolve_artifact_version` — def, line 984, span 8
- `resolve_artifact` — def, line 994, span 8
- `_artifact_versions_dir` — def, line 1004, span 10
- `_ensure_under_versions_root` — def, line 1016, span 4
- `_version_metadata` — def, line 1022, span 14
- `append_event` — def, line 1038, span 8
- `slugify` — def, line 1048, span 5

## `shared-ui/app.js` — 2,376 lines

- `localIsoDate` — function, line 74, span 15
- `normalizeMode` — function, line 89, span 4
- `projectMode` — function, line 93, span 4
- `projectWorkspacePath` — function, line 97, span 8
- `setMode` — function, line 105, span 25
- `renderProject` — function, line 130, span 33
- `renderChats` — function, line 163, span 34
- `selectProject` — function, line 197, span 27
- `selectChat` — function, line 224, span 10
- `updateChatHeader` — function, line 234, span 12
- `refreshContextMeter` — function, line 246, span 6
- `renderContextMeter` — function, line 252, span 14
- `refreshEverydayWorkspace` — function, line 266, span 5
- `refreshTelegramSyncPanel` — function, line 271, span 7
- `renderTelegramSyncPanel` — function, line 278, span 27
- `renderTelegramList` — function, line 305, span 13
- `simulateTelegramIngestFromUi` — function, line 318, span 22
- `prepareTelegramReportOutboxFromUi` — function, line 340, span 20
- `refreshProjectWorkspace` — function, line 360, span 8
- `renderProjectWorkspace` — function, line 368, span 18
- `questXpForTask` — function, line 386, span 7
- `renderQuestTaskRows` — function, line 393, span 21
- `questDemoRow` — function, line 414, span 6
- `renderWorkspaceList` — function, line 420, span 8
- `renderProjectGoals` — function, line 428, span 18
- `createProjectGoalFromUi` — function, line 446, span 15
- `saveProjectContext` — function, line 461, span 12
- `refreshMessages` — function, line 473, span 16
- `syncComposerAvailability` — function, line 489, span 24
- `renderChatWelcome` — function, line 513, span 21
- `renderChatMessages` — function, line 534, span 17
- `scrollChatThreadAfterRender` — function, line 551, span 14
- `renderMessageBubble` — function, line 565, span 11
- `renderMarkdown` — function, line 576, span 19
- `renderTypingBubble` — function, line 595, span 9
- `appendLocalMessage` — function, line 604, span 6
- `handleSlashCommand` — function, line 610, span 42
- `renderNoActiveRun` — function, line 652, span 5
- `el` — function, line 657, span 7
- `stageLabel` — function, line 664, span 5
- `isRuntimeTerminalStatus` — function, line 669, span 5
- `formatElapsed` — function, line 674, span 7
- `stopRuntimePolling` — function, line 681, span 7
- `startRuntimePolling` — function, line 688, span 28
- `refreshLatestRun` — function, line 716, span 28
- `renderRunEvents` — function, line 744, span 13
- `applyConsoleMode` — function, line 757, span 19
- `normalizeActivityTab` — function, line 776, span 4
- `applyConsoleActivityTab` — function, line 780, span 32
- `setConsoleActivityTab` — function, line 812, span 12
- `renderTerminalOutput` — function, line 824, span 49
- `setupTerminalScrollTracking` — function, line 873, span 10
- `refreshTerminalOutput` — function, line 883, span 13
- `syncTerminalPolling` — function, line 896, span 16
- `closeActivityDetail` — function, line 912, span 5
- `setConsoleMode` — function, line 917, span 7
- `renderToolbox` — function, line 924, span 51
- `renderHeaderStatus` — function, line 975, span 18
- `renderProgressPanel` — function, line 993, span 37
- `refreshDiffOutput` — function, line 1030, span 33
- `groupToolEvents` — function, line 1063, span 20
- `eventDetailText` — function, line 1083, span 15
- `stepBody` — function, line 1098, span 6
- `safeParsePayload` — function, line 1104, span 11
- `eventTitle` — function, line 1115, span 34
- `payloadDetail` — function, line 1149, span 31
- `isThinkingEvent` — function, line 1180, span 4
- `isResultEvent` — function, line 1184, span 4
- `isToolishEvent` — function, line 1188, span 4
- `isToolCallEvent` — function, line 1192, span 4
- `isActionishEvent` — function, line 1196, span 4
- `toolIcon` — function, line 1200, span 8
- `toolName` — function, line 1208, span 22
- `toolTarget` — function, line 1230, span 21
- `eventTag` — function, line 1251, span 23
- `normalizedRunStatus` — function, line 1274, span 8
- `truncateMiddle` — function, line 1282, span 7
- `shortenPath` — function, line 1289, span 5
- `eventTagClass` — function, line 1294, span 8
- `eventTime` — function, line 1302, span 15
- `renderTierBadge` — function, line 1317, span 10
- `scheduleTierPreview` — function, line 1327, span 5
- `previewTier` — function, line 1332, span 19
- `initTierBadge` — function, line 1351, span 12
- `consumeTierOverride` — function, line 1363, span 4
- `initComposerAttachments` — function, line 1367, span 35
- `createMessageAndRun` — function, line 1402, span 52
- `apiFetch` — function, line 1454, span 6
- `applyTheme` — function, line 1460, span 11
- `renderAppearanceSettings` — function, line 1471, span 18
- `setWorkspaceView` — function, line 1489, span 27
- `renderStageSteps` — function, line 1516, span 15
- `startLiveProgressPolling` — function, line 1531, span 6
- `stopLiveProgressPolling` — function, line 1537, span 10
- `folderTreeRow` — function, line 1547, span 13
- `renderFolderTree` — function, line 1560, span 68
- `setSettingsOpen` — function, line 1628, span 7
- `refreshSettings` — function, line 1635, span 9
- `updateTheme` — function, line 1644, span 11
- `currentApiMode` — function, line 1655, span 4
- `formatBytes` — function, line 1659, span 5
- `escapeHtml` — function, line 1664, span 5
- `hydrateState` — function, line 1669, span 47
- `selectCreatedChatLocally` — function, line 1716, span 8
- `createChatForPrompt` — function, line 1724, span 31
- `createNewChat` — function, line 1755, span 11
- `openProjectModal` — function, line 1766, span 14
- `closeProjectModal` — function, line 1780, span 7
- `createNewProject` — function, line 1787, span 12
- `showDirectoryBrowser` — function, line 1799, span 9
- `browseTo` — function, line 1808, span 34
- `browserGoUp` — function, line 1842, span 10
- `openSelectedFolder` — function, line 1852, span 19
- `deleteProject` — function, line 1871, span 9
- `deleteChat` — function, line 1880, span 9
- `hydrateWorkspaceTree` — function, line 1889, span 15
- `setProjectWorkspaceCollapsed` — function, line 1904, span 10
- `setPanelHidden` — function, line 1914, span 10
- `setAgentConsoleCollapsed` — function, line 1924, span 22
- `initLayoutControls` — function, line 1946, span 122
- `applyEnvBadge` — function, line 2068, span 215
- `setupNotifications` — function, line 2283, span 11
- `showBrowserNotification` — function, line 2294, span 7
- `connectSSE` — function, line 2301, span 76

