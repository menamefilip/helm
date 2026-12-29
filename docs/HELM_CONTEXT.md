# HELM_CONTEXT

Generated: 2026-12-29 21:47:36
Project: HELM
Root: `/home/filip/ObsidianVault/helm/dev`

## Purpose

Compact current-state context for agents working in this codebase. Read this before inspecting source files. Prefer the indexes below over whole-file reads.

## Operating Rules

- Treat this file plus `HELM_SYSTEM_MAP.md`, `FILE_INDEX.md`, and `API_INDEX.md` as the first-stop project map.
- For files marked large, inspect symbols/headings first and read bounded chunks.
- Do not rely on old chat history when this index exists; verify against code.
- For UI changes, run syntax checks and browser smoke tests when applicable.
- For backend/API changes, update tests and `API_INDEX.md` together.

## Detected Shape

- Scanned files: 227
- API routes detected: 96
- Frontend fetch calls detected: 222
- DB/table hints detected: 30
- Large files: 5

## Current Milestone / Routing Notes

- **M26 — Agent Console minimization completed (2026-08-22)**; commit `cf0b600`.
- **M27 — safe project-folder lifecycle and release-path hardening was deployed to Live at `b08441f` on 2026-10-21.** Live is a separate checkout; `b08441f` is the historical M27 release baseline, not a substitute for reading the current Live HEAD. The responsive-layout, chat-home, first-prompt, and runtime-toolset follow-up was promoted in code release `ed8c2f5`; later documentation-only commits may advance Live HEAD without changing that code release. Dev additionally contains the same fixes. Project deletion removes Helm-linked records but never deletes `root_path` or user files; existing-folder opening is restricted to resolved descendants of home. Only the guarded deploy promotes committed Dev HEAD to Live; it backs up SQLite and verifies health.

- Previous uncommitted Live edits were preserved in a stash and were not applied to the deployed tree. The exact patch is stored under HelmDev profile scratch.
- **Bug triage update (2026-10-26):** fixed responsive header/composer overflow and the no-chat experience. With a project selected, Helm shows a ChatGPT-like welcome, enables the composer without an active chat, and creates/selects a chat on the first prompt before using the existing run-loop. Fifteen static regression checks were added; the full isolated Dev suite now passes 318 tests with 332 warnings. Scratch browser smoke verified mode and `+ chat` locks during create, fallback after a simulated post-create state 503, persisted user/assistant messages, completed fake-runtime run, assistant visible in the thread, unselected welcome after reload, and 0 JS errors. Stale message requests/errors no longer overwrite local edits or a newly selected chat; `refreshLatestRun()` hydrates `activeRun` for terminal polling. Empty existing chats now describe continuing in the selected chat. A runtime test exposed that the `helmdev` CLI profile has no default tools; Helm now adds `file,terminal` per Hermes CLI invocation without changing profile-global settings, preserves explicit separated/equals toolset overrides, and leaves custom non-Hermes commands unchanged. The launcher can read `input.md` and run coding commands. Dev HTTP smoke returned 200 for health, home, JS, and logo. M28 is active: make Helm Live a full IDE for the Dev source; priorities and acceptance criteria are in [HELM_LIVE_IDE_ROADMAP.md](HELM_LIVE_IDE_ROADMAP.md). M28.1 Dev-only status: projects now have persistent `source_root`, separate from managed `root_path` and run artifacts; `PUT /api/projects/{id}/source-root` accepts only configured allow-listed directories, and `/api/workspace/tree` uses that root with traversal/symlink containment checks. No Live DB/project was configured. Runtime deliberately returns HTTP 409 for any project with `source_root` until a real OS-level sandbox is verified. Verification: `scripts/verify_dev.sh --http-smoke` passed; isolated suite 325 passed with 346 warnings and all four HTTP checks returned 200. Report is retained under HelmDev profile scratch. The active `helmdev` Hermes profile explicitly uses the local backend; Docker has no cached image, and `bwrap`/`firejail` plus usable rootless `unshare` are unavailable. Do not claim source edits are sandboxed. Next: establish and verify an isolated runtime boundary, then enable source-root runs and configure Live only with separate approval.
- Current migrated topology: Live `/home/filip/ObsidianVault/helm/live`, DB `/home/filip/ObsidianVault/helm/data/workspace.db`, workspace `/home/filip/ObsidianVault/helm/workspace-live`; Dev `/home/filip/ObsidianVault/helm/dev`, DB `/home/filip/ObsidianVault/helm/dev/data/dev/workspace.db`, workspace `/home/filip/ObsidianVault/helm/workspace-dev`. Live edits/deploy require explicit approval and the guarded script.
- `docs/HELM_LIVE_IDE_ROADMAP.md` is the **single canonical active roadmap** for priorities and next steps. `HELM_ROADMAP.md` plus `helm/ui/helm-roadmap.md/.html` are compatibility redirects only; the refresh/snapshot scripts still require those legacy paths, so keep the state marker but never maintain competing roadmap content there. The user-facing views are `helm/ui/helm-live-ide-roadmap.md/.html`. Terminology is defined once in [[HELM_GLOSSARY]]; keep local commit, GitHub push, and Live deploy distinct. The M10–M15 plan and polish backlog are historical references, not task-priority sources.
- M22c — Symbol index (code lookup): prompt-targeted `load_symbol_index()` in `app/workspace.py` replaces grep round-trips; `docs/CODE_INDEX.md` is auto-regenerated by a `core.hooksPath` pre-commit hook. Honest measured saving is +0.3% (~368 tokens); the +7.6% claim was overstated by local-variable false positives (fixed via `JS_MAX_INDENT=2`).
- M20/M21 — Run provenance & Live sidebar tree: `runs.base_commit` records git HEAD at creation; derived fields (`changes`) diff against it and return `None` rather than fabricating from ambient working-tree state. Live sidebar tree renders `/api/workspace/tree` with lazy expansion and symlink-cycle guard.
- M19 — Tool harvest dual-shape fix: reading only `tool_calls` rows dropped 96% of real activity (358→13). Correct predicate reads both `tool_calls` and `tool_name` shapes. `scripts/audit_tool_harvest_coverage.py` proves aggregate coverage.
- M18 — Run lifecycle dead-end fixed: 16/18 runs were parked in `review` because no code performed `review→final_output`. `_assess_run_completion` auto-completes only clean runs; failing tests, tracebacks, and external actions stay in `review`. `needs_attention` + `attention_reason` flag blocked runs for Filip.
- M17 — Adaptive context tiers: `classify_context_tier()` (deterministic, Slovak stem matching) selects XS/S/M/L. Typical spread: XS 72B, S ~8KB, M ~18KB, L ~30KB → ~52% saving. Section order by value density; user prompt survives every tier. `context_tier_selected` event + `GET /api/context/tier-stats`.
- M16 — Helm-as-coding-tool: tool activity harvested from runtime state.db; stdout streamed line-by-line; Diff panel; workspace tree. Deadlock/timeout/watchdog fixes proven by `scripts/probe_runtime_streaming.py`.
- M15a — Persistent project run summaries; M14c — TEAM bridge (self-report vs verified evidence); M14b — hybrid retrieval; M14 — TEAM workflow UI; M13 — Basic/Expert Agent Console.
- Tutor policy/gate has been removed: no `app/tutor_policy.py`, no `/api/tutor/classify`, no LEARN-mode tutor gating.
- Runtime context stack (injection order): navigation maps (`HELM_SYSTEM_MAP` → `HELM_CONTEXT` → `FILE_INDEX` → `API_INDEX` → `UI_INDEX` → `TOKEN_USAGE_OPTIMIZATION`) → symbol index → retrieved chunks → workflow governance → runtime contracts → prompt.
- Runtime runs under `helmdev` Hermes profile (own config + `auth.json`); fallback chain `omniroute → nous`. Provider settings on the main profile do NOT apply to Helm runs.
- helmdev profile has fallback providers: `omniroute` -> `nous` (main Hermes falls back to `omniroute`). Long runs no longer die on a single provider 429.
- Shared UI is split: `shared-ui/index.html`, `shared-ui/styles.css`, `shared-ui/app.js`; edit the repo copy, then `python scripts/sync_shared_ui.py`.

## Key Files

- `app/main.py` — backend/api; 495 lines; database-related
- `app/routes/__init__.py` — backend/api; 0 lines; no special notes
- `app/routes/chats.py` — backend/api; 284 lines; defines API routes, calls API endpoints
- `app/routes/context.py` — backend/api; 71 lines; defines API routes, calls API endpoints
- `app/routes/core.py` — backend/api; 177 lines; defines API routes, calls API endpoints
- `app/routes/everyday.py` — backend/api; 63 lines; defines API routes, calls API endpoints
- `app/routes/goals.py` — backend/api; 103 lines; defines API routes, calls API endpoints
- `app/routes/memory.py` — backend/api; 111 lines; defines API routes, calls API endpoints
- `app/routes/projects.py` — backend/api; 750 lines; defines API routes, calls API endpoints
- `app/routes/runs.py` — backend/api; 855 lines; database-related, defines API routes, calls API endpoints
- `app/routes/settings.py` — backend/api; 70 lines; defines API routes, calls API endpoints
- `app/routes/telegram.py` — backend/api; 219 lines; database-related, defines API routes, calls API endpoints
- `app/routes/terminal.py` — backend/api; 112 lines; defines API routes, calls API endpoints
- `app/routes/workflows.py` — backend/api; 220 lines; defines API routes, calls API endpoints
- `.github/workflows/ci.yml` — config; 27 lines; no special notes
- `app/db.py` — data/schema; 462 lines; database-related
- `/home/filip/ObsidianVault/helm/ui/helm-roadmap.html` — frontend/ui; 24 lines; no special notes
- `/home/filip/ObsidianVault/helm/ui/index.html` — frontend/ui; 347 lines; no special notes
- `shared-ui/app.js` — frontend/ui; 3273 lines; large-file: read by symbol/section/chunk, not whole, calls API endpoints
- `shared-ui/index.html` — frontend/ui; 347 lines; no special notes
- `shared-ui/styles.css` — frontend/ui; 2721 lines; large-file: read by symbol/section/chunk, not whole
- `shared-ui/ui/boot.js` — frontend/ui; 813 lines; calls API endpoints
- `shared-ui/ui/chat.js` — frontend/ui; 249 lines; no special notes
- `shared-ui/ui/composer.js` — frontend/ui; 149 lines; calls API endpoints
- `shared-ui/ui/console.js` — frontend/ui; 624 lines; no special notes
- `shared-ui/ui/events.js` — frontend/ui; 250 lines; no special notes
- `shared-ui/ui/everyday.js` — frontend/ui; 87 lines; calls API endpoints
- `shared-ui/ui/fileviewer.js` — frontend/ui; 166 lines; calls API endpoints
- `shared-ui/ui/projects.js` — frontend/ui; 192 lines; no special notes
- `shared-ui/ui/settings.js` — frontend/ui; 41 lines; calls API endpoints
- `shared-ui/ui/state.js` — frontend/ui; 111 lines; no special notes
- `shared-ui/ui/tree.js` — frontend/ui; 395 lines; calls API endpoints
- `shared-ui/ui/view.js` — frontend/ui; 94 lines; no special notes
- `shared-ui/ui/workspace.js` — frontend/ui; 114 lines; no special notes
- `shared-ui/vendor/monaco/base/worker/workerMain.js` — frontend/ui; 24 lines; large-file: read by symbol/section/chunk, not whole
- `shared-ui/vendor/monaco/basic-languages/abap/abap.js` — frontend/ui; 11 lines; no special notes
- `shared-ui/vendor/monaco/basic-languages/apex/apex.js` — frontend/ui; 11 lines; no special notes
- `shared-ui/vendor/monaco/basic-languages/azcli/azcli.js` — frontend/ui; 11 lines; no special notes
- `shared-ui/vendor/monaco/basic-languages/bat/bat.js` — frontend/ui; 11 lines; no special notes
- `shared-ui/vendor/monaco/basic-languages/bicep/bicep.js` — frontend/ui; 12 lines; no special notes
- `shared-ui/vendor/monaco/basic-languages/cameligo/cameligo.js` — frontend/ui; 11 lines; no special notes
- `shared-ui/vendor/monaco/basic-languages/clojure/clojure.js` — frontend/ui; 11 lines; no special notes
- `shared-ui/vendor/monaco/basic-languages/coffee/coffee.js` — frontend/ui; 11 lines; no special notes
- `shared-ui/vendor/monaco/basic-languages/cpp/cpp.js` — frontend/ui; 11 lines; no special notes
- `shared-ui/vendor/monaco/basic-languages/csharp/csharp.js` — frontend/ui; 11 lines; no special notes
- `shared-ui/vendor/monaco/basic-languages/csp/csp.js` — frontend/ui; 11 lines; no special notes
- `shared-ui/vendor/monaco/basic-languages/css/css.js` — frontend/ui; 13 lines; no special notes
- `shared-ui/vendor/monaco/basic-languages/cypher/cypher.js` — frontend/ui; 11 lines; no special notes
- `shared-ui/vendor/monaco/basic-languages/dart/dart.js` — frontend/ui; 11 lines; no special notes
- `shared-ui/vendor/monaco/basic-languages/dockerfile/dockerfile.js` — frontend/ui; 11 lines; no special notes
- `shared-ui/vendor/monaco/basic-languages/ecl/ecl.js` — frontend/ui; 11 lines; no special notes
- `shared-ui/vendor/monaco/basic-languages/elixir/elixir.js` — frontend/ui; 11 lines; no special notes
- `shared-ui/vendor/monaco/basic-languages/flow9/flow9.js` — frontend/ui; 11 lines; no special notes
- `shared-ui/vendor/monaco/basic-languages/freemarker2/freemarker2.js` — frontend/ui; 13 lines; no special notes
- `shared-ui/vendor/monaco/basic-languages/fsharp/fsharp.js` — frontend/ui; 11 lines; no special notes
- `shared-ui/vendor/monaco/basic-languages/go/go.js` — frontend/ui; 11 lines; no special notes
- `shared-ui/vendor/monaco/basic-languages/graphql/graphql.js` — frontend/ui; 11 lines; no special notes
- `shared-ui/vendor/monaco/basic-languages/handlebars/handlebars.js` — frontend/ui; 11 lines; no special notes
- `shared-ui/vendor/monaco/basic-languages/hcl/hcl.js` — frontend/ui; 11 lines; no special notes
- `shared-ui/vendor/monaco/basic-languages/html/html.js` — frontend/ui; 11 lines; no special notes
- `shared-ui/vendor/monaco/basic-languages/ini/ini.js` — frontend/ui; 11 lines; no special notes
- `shared-ui/vendor/monaco/basic-languages/java/java.js` — frontend/ui; 11 lines; no special notes
- `shared-ui/vendor/monaco/basic-languages/javascript/javascript.js` — frontend/ui; 11 lines; no special notes
- `shared-ui/vendor/monaco/basic-languages/julia/julia.js` — frontend/ui; 11 lines; no special notes
- `shared-ui/vendor/monaco/basic-languages/kotlin/kotlin.js` — frontend/ui; 11 lines; no special notes
- `shared-ui/vendor/monaco/basic-languages/less/less.js` — frontend/ui; 12 lines; no special notes
- `shared-ui/vendor/monaco/basic-languages/lexon/lexon.js` — frontend/ui; 11 lines; no special notes
- `shared-ui/vendor/monaco/basic-languages/liquid/liquid.js` — frontend/ui; 11 lines; no special notes
- `shared-ui/vendor/monaco/basic-languages/lua/lua.js` — frontend/ui; 11 lines; no special notes
- `shared-ui/vendor/monaco/basic-languages/m3/m3.js` — frontend/ui; 11 lines; no special notes
- `shared-ui/vendor/monaco/basic-languages/markdown/markdown.js` — frontend/ui; 11 lines; no special notes
- `shared-ui/vendor/monaco/basic-languages/mdx/mdx.js` — frontend/ui; 11 lines; no special notes
- `shared-ui/vendor/monaco/basic-languages/mips/mips.js` — frontend/ui; 11 lines; no special notes
- `shared-ui/vendor/monaco/basic-languages/msdax/msdax.js` — frontend/ui; 11 lines; no special notes
- `shared-ui/vendor/monaco/basic-languages/mysql/mysql.js` — frontend/ui; 11 lines; no special notes
- `shared-ui/vendor/monaco/basic-languages/objective-c/objective-c.js` — frontend/ui; 11 lines; no special notes
- `shared-ui/vendor/monaco/basic-languages/pascal/pascal.js` — frontend/ui; 11 lines; no special notes
- `shared-ui/vendor/monaco/basic-languages/pascaligo/pascaligo.js` — frontend/ui; 11 lines; no special notes
- `shared-ui/vendor/monaco/basic-languages/perl/perl.js` — frontend/ui; 11 lines; no special notes
- `shared-ui/vendor/monaco/basic-languages/pgsql/pgsql.js` — frontend/ui; 11 lines; no special notes

## Large / Chunk-Only Files

- `shared-ui/app.js` — 152681 bytes, 3273 lines
- `shared-ui/styles.css` — 88966 bytes, 2721 lines
- `shared-ui/vendor/monaco/base/worker/workerMain.js` — 376515 bytes, 24 lines
- `shared-ui/vendor/monaco/editor/editor.main.css` — 131858 bytes, 8 lines
- `shared-ui/vendor/monaco/editor/editor.main.js` — 3766654 bytes, 71 lines

## Current Verification Standard

- Run the project test suite or targeted tests for changed areas.
- For web UI work, smoke in browser and check console errors.
- For generated indexes, re-run `codebase_index_profile.py` and review diffs before trusting stale docs.
