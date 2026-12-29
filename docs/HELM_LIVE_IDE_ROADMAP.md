# Helm Live → Full IDE: priority roadmap

> This is the sole active roadmap for Helm Live as a full IDE. It owns the current baseline, priority order, phased acceptance criteria, and the next implementation slice. This is not deployment approval; each phase is built and verified in Dev, and Live deploy still needs explicit approval.

**Goal:** Make Helm Live a dependable prompt-driven IDE for the Helm Dev source repository, without editing the Live application checkout or conflating commits, GitHub pushes, and Live deployments.

**Architecture boundary:** The Live web app and its DB/workspace stay separate from the code target. Coding runs may target `/home/filip/ObsidianVault/helm/dev`; run artifacts stay under `/home/filip/ObsidianVault/helm/workspace-live`. A project workspace path and a source-repository path must be represented separately.

## Current baseline (verified 2026-10-26)

- Live UI: `http://home-server.tail2f547f.ts.net:8790/`; Dev UI: port `8791`.
- Live code release is `ed8c2f5`; current checkout HEAD was `6653443` after a docs-only glossary promotion.
- Live project `Helm Dev` has a managed workspace under `workspace-live/domains/ai-it/active/helm-dev`; its `CONTEXT.md` points the runtime to the actual Dev source repository.
- A Live run successfully read a Dev repository file and Git HEAD, and a separate scratch-file read/write check passed. No Dev source file was edited in that smoke test.
- The Live project's visible tree still contains the managed workspace files, not the Dev repository. Runtime CWD is a per-run artifacts directory. Automatic project-map/retrieval and Diff/base-commit paths currently resolve from the Live workspace/Live checkout, not the Dev source repository.
- Hermes child runs receive `file,terminal`; their file tools can reach paths outside the selected project. The Agent Console reported zero tool events during real tool use, so telemetry is not yet a reliable audit trail.

## M28.1 execution status — 2026-10-27 (Dev only)

- Implemented `projects.source_root` persistence and migration, separate from managed `root_path` and run artifact paths. `PUT /api/projects/{id}/source-root` accepts only an existing, canonical, exact allow-listed directory; the default allowlist is the Dev checkout and tests can inject a scratch allowlist.
- `/api/workspace/tree?project_id=…` now browses the attached source root. It rejects absolute/`..` paths and omits symlink targets outside the root. Changing a source root is blocked during running/token-waiting project runs.
- **Fail-closed runtime guard:** any project with a non-empty `source_root` gets HTTP 409 at runtime start until a real OS-level sandbox is configured and verified. No source editing is enabled by prompt-only policy.
- Sandbox audit: active `helmdev` profile explicitly uses `terminal.backend=local`; Docker daemon is available (29.3.1) but has no cached image; `bwrap`/`firejail` are absent and rootless user/mount `unshare` fails with `Operation not permitted`. No Hermes profile/provider settings were changed and no image was pulled.
- Verification (2026-10-27): 7 focused M28.1 tests pass; `scripts/verify_dev.sh --http-smoke` passes, including the isolated full suite (325 passed, 346 warnings) and HTTP 200 for `/health`, `/`, `/app.js`, and the logo. Live DB/project state and Live checkout are untouched; no deploy or GitHub push has occurred.
- Remaining to complete P0.1: establish a verified per-run filesystem boundary for file and terminal tools, then test allowed-root writes and denied traversal/symlink/outside paths. Only after that should source-root runtime be enabled or the existing Live `Helm Dev` project configured.
- **P0.1 sandbox update (2026-10-28):** isolated Hermes profile `helmdev-sandbox` (Docker backend, image `helmdev-source-sandbox:m28-1`, network off, non-persistent, host-user) created from `helmdev`; active `helmdev` profile unchanged. Helm now builds per-run mounts for source-root projects: source root rw at `/workspace` (+ host-path alias), `.git` and `data` overlaid read-only, run artifacts rw at `/run-artifacts` (+ host-path alias). Runtime stays fail-closed (409) unless profile config and image presence verify. Verified: real Docker boundary probe through Hermes `terminal`+`file` tools — allowed writes OK, `.git` writes denied (read-only FS), Live checkout path inaccessible, container rootfs `/etc` write denied; full Dev suite 326 passed + HTTP smoke 200×4. Live DB/project still untouched; no deploy/push. Remaining before enabling source-root runs in Live: independent review, then separate explicit approval for Live configuration.

## Confirmed limitation inventory

- **Source tree mismatch (P1.1/P1.2):** the Live `Helm Dev` project root is a managed workspace; only `CONTEXT.md`/`README.md` are in its tree. Its context points at Dev, but `workspace/tree`, VS Code, project-file APIs and external-root normalization are still based on the managed root.
- **CWD and retrieval mismatch (P1.1/P2.1):** child runtime CWD and artifacts are under `workspace-live/runs/...`; automatic maps, symbol lookup and retrieved chunks use Live workspace/Live checkout roots, not the Dev repo. Absolute paths or explicit `cd /home/filip/ObsidianVault/helm/dev` are required today.
- **Git visibility mismatch (P1.3):** run base commit and the Diff panel derive from the Live application's `__file__` checkout. They will not reliably report edits made in the Dev source repo.
- **Run continuity/context (P2.2):** generated `input.md` includes the current prompt, project context, selected maps/chunks/contracts and up to three project summaries; it does not include the full visible chat transcript or Telegram history. Context is tiered XS/S/M/L (~300/2k/5k/8.5k tokens); project maps cap at 2,500 chars/file and retrieval at eight 900-char chunks.
- **Input/run bounds (P3):** prompt content is capped at 20,000 characters; timeout defaults to 900 seconds with a 1,800-second maximum. No native file-attachment input was found; the `+` composer control is currently unwired.
- **IDE interaction (P1.2/P3.3):** Terminal now has an interactive shell (DONE 2026-12-27, P1.8): `POST /api/projects/{id}/terminal/sessions` + WebSocket `/api/terminal/sessions/{id}`, bash inside the sandbox image (network off, source root mounted rw at `/workspace`, host pty for proper TTY), fail-closed 409 without a verified source root + sandbox; run-tail output remains on the same tab below the session block. Known gaps: no scrollback pager (ANSI stripped, plain `<pre>` view), session dies on server restart, one session per open tab (not persisted). The VS Code action uses client-side `vscode://file/`, not remote server access. MAP is a static preview, not a functional code explorer.
- **Tool and model parity (P2.4/P3):** child CLI receives only `file,terminal`; it does not inherit Telegram's broader tools such as browser/web, skill/memory operations, or subagent delegation. It runs through the separate `helmdev` profile; the Live UI does not expose the actual model/provider.
- **Observability (P2.4):** actual scratch file reads/writes and Hermes tool calls succeeded, but Helm Live reported `tool_count=0`; don't rely on the current tool counter or Diff panel as the source-repo audit trail.
- **Mode/selection (P3.2):** `Helm Dev` currently uses `sideproject`; mode filters hide it in Work/Learn, new chats inherit project mode, and the API defaults selection to the first project in that mode.
- **Security and data safety (P0):** the Live UI has no app-level login/auth middleware found; network/Tailscale ACL appears to be the access boundary, but the ACL itself was not audited. File/terminal operate with Filip's OS permissions and can access outside the selected project; project-context rules are not a sandbox. Project deletion removes DB-linked chats/runs/metadata (the folder remains); recovery currently depends on a database backup.
- **Release boundary (intentional):** prompts edit Dev only when directed there; they do not commit, GitHub-push, or update the running Live application automatically. Keep those as separate reviewed steps.

## Priority order

### P0 — Safety and recoverability before broad source access

1. **Constrain code execution to an explicit target.** Add a persistent per-project `source_root`/allowed-root policy distinct from `workspace_root` and `artifact_root`. File operations must reject traversal and symlink escapes; terminal commands must start in the selected source root and be constrained to approved roots. Do not rely only on `CONTEXT.md` as a security boundary.
2. **Make risky actions enforceable.** Keep local edits/tests available, but require an explicit approval path for destructive project/file deletion, external sends, GitHub push, and Live deployment. Verify the server-side gate; a prompt instruction alone is not a hard guard.
3. **Add recovery for project/chat deletion.** Use soft-delete/trash or an explicit restore path backed by verified SQLite backups. Preserve current confirmation, make the affected records clear, and test restore without losing later projects/runs.
4. **Verify the Live access boundary.** The app has no sign-in screen and binds on `0.0.0.0`; verify Tailscale/firewall ACLs and add app-level authentication/CSRF protection if the network boundary is insufficient.

**P0 acceptance:** a Live coding run can edit only its approved Dev source/workspace roots; attempts outside are blocked; Live application code and real DB are not writable by a normal coding run; destructive records can be restored; unauthenticated/untrusted network access is denied.

### P1 — Make the Dev repository a real, persistent IDE workspace

5. **Persist the source root without rehoming it.** Replace the current “all project roots must be under `HELM_WORKSPACE_ROOT`” normalization for explicitly allow-listed code repositories. Keep project metadata and run artifacts in Live workspace, while a separate, validated `source_root` points to `/home/filip/ObsidianVault/helm/dev`.
6. **Expose the actual source tree.** Make tree browsing, file open/save, rescan, and editor tabs operate on `source_root`. The tree must survive a Live service restart and display files such as `app/main.py`, `shared-ui/`, `tests/`, and `docs/`.
7. **Replace local `vscode://file/` links with a remote editor path.** Use a server-backed editor (or a supported remote VS Code/code-server connection) so clicks open the server's Dev files, not a same-named path on the browser user's local machine.
8. **Provide a real interactive terminal for the selected source root.**
   DONE 2026-12-27: interactive shell block in the Terminal tab with visible
   CWD header, Enter-to-send input, Ctrl-C interrupt, Stop (kills shell +
   container), 256 KB output ring buffer, 15 min idle / 1 h hard session cap,
   fail-closed P0 gate (verified source root + sandbox image). Still open:
   scrollback pager / ANSI rendering (currently stripped), session persistence
   across server restart.

**P1 acceptance:** selecting `Helm Dev` shows the actual Dev repository; terminal/editor CWD is the Dev repo; relative paths work there; source root survives restart; Live checkout and both DB/workspace roots remain separate.

### P1 — Make Git/change reporting target the source repository

9. **Use project `source_root` for Git metadata.** Capture the Dev source HEAD at run start; compute changed files/status/diff against that repository, not `Path(__file__)` in the Live checkout.
10. **Show reviewable change state.** Distinguish modified, staged, untracked, and committed changes; label the repository and base SHA. Ensure the Agent Console Diff panel shows Dev source changes and never implies a run-scoped diff if it is repo-wide.
11. **Preserve the agreed release vocabulary.** A local Dev commit, GitHub push, and guarded Live deploy remain distinct. Never auto-commit, push, or deploy as a side effect of a coding run.

**P1 acceptance:** a scratch source edit appears in Dev `git status` and the Live IDE Diff panel, but not in the Live app checkout; the run baseline is the Dev repo HEAD; push/deploy still require separate intent/approval.

### P2 — Ground coding runs in Dev and preserve useful continuity

12. **Point retrieval and code maps at `source_root`.** Load Dev `HELM_CONTEXT`, `HELM_SYSTEM_MAP`, `FILE_INDEX`, `API_INDEX`, symbol index, and targeted code chunks from Dev. Keep Live workspace policies/artifacts separate. Do not silently retrieve stale Live code when the task targets Dev.
13. **Improve multi-turn continuity.** DONE 2026-12-27: `input.md` now
    carries a bounded "Recent chat transcript" section (6 messages x 400
    chars, latest-first, current prompt excluded, dropped in tier XS),
    fed by `_recent_chat_transcript()` in `app/routes/chats.py` through
    `render_chat_history()` in `app/workspace.py`. Covered by
    `tests/test_run_continuity.py` (3 tests). Full transcript/session
    handoff beyond the cap remains open if follow-ups still lose context.
14. **Make context controls understandable.** Show the chosen XS/S/M/L tier and truncation; let Filip override the tier per run. Keep large repositories on demand rather than pretending the whole repo is in context.
15. **Show the actual model/provider and runtime limits.** The child uses the separate `helmdev` profile; expose model/provider/fallback, quota waits, and the run timeout. The UI currently does not provide a model picker or dependable provider visibility.

**P2 acceptance:** a fresh run can locate Dev code without relying on Telegram history, a follow-up run retains relevant decisions, truncation/provider/timeouts are visible, and all injected source paths are verifiably from Dev.

### P2 — Make runtime activity and verification trustworthy

16. **Fix tool-event telemetry.** LARGELY DONE (M19 dual-shape harvest +
    `_harvest_runtime_tool_events` in `/api/runs/{id}/live`); verified
    2026-12-27 on a real run (run 24: `tool_count: 2` with actual
    `read_file` events from `runtime_state_db`). Remaining: the
    HELM_CONTEXT reference to `scripts/audit_tool_harvest_coverage.py`
    points at a file that no longer exists in the tree.
17. **Surface test results and changed files.** At completion, report exact command, exit code, test result, target repo, and diff. Do not mark clean success solely because the model returned a final message.
18. **Support cancel/retry/resume clearly.** Show whether the run is executing, waiting for provider quota, needs review, or finished; cancellation must terminate the child process and preserve artifacts.

**P2 acceptance:** the same real runtime call appears in the Agent Console and run API, test output is available and bounded, and failures/timeouts cannot appear as verified completion.

### P3 — Convenience and parity

19. **Add file intake.** DONE 2026-12-27 (scope: inline text): the `+`
    control now opens a file picker and inlines the file's text into the
    composer as a fenced block (12k-char cap, language-tagged, no upload
    endpoint, no storage). Drag-and-drop and real attachment storage are
    still open if needed.
20. **Persist workspace selection and mode.** DONE 2026-12-29: mode and
    project now persist in localStorage (`helm.uiMode`,
    `helm.activeProjectSlug`); boot restores the saved mode (validated
    against the known mode set, default `sideprojekt`) and passes the saved
    slug to `hydrateState` as the preferred project. Static tests pin the
    write and restore paths (`test_shared_ui_static.py`).
21. **Add a functional codebase map.** The current MAP tab is a static preview, not a repository explorer.
23. **Tiling panel manager (phase 2 — deferred by Filip 2026-12-27).**
    SHELL is a dedicated workspace view (tab beside CHAT) after today's
    change; next step would be a tiling manager letting several panels
    (chat + shell + console) show side by side with a left-side selector.
    Deliberately parked until the polish/quest/map work lands.
22. **Offer an intentional Telegram bridge, not implicit history mixing.** Keep Live chats separate by default; if useful, add explicit import/export of a selected summary or run report. Telegram inbox sync is read-oriented and external send remains a separate approved action.

## Definition of done: “Helm Live is a full IDE”

- A fresh Live page opens the `Helm Dev` project and its tree shows the Dev source repository.
- The editor and terminal operate on `/home/filip/ObsidianVault/helm/dev`; artifacts remain under the Live workspace.
- A test edit is visible in Dev Git status and in the Live IDE diff; the Live checkout and DB remain untouched.
- Dev indexes/context feed retrieval; relevant prior decisions survive a follow-up run without requiring the Telegram transcript.
- Tool events, CWD, changed files, and test results are accurate and inspectable.
- Access, path scope, deletion recovery, external sends, GitHub push, and Live deploy have tested gates.
- Local commit, GitHub push, and Live deploy remain separate operations.

## Refactor track (codebase split) — active 2026-12-10

Behaviour-preserving modularization, no roadmap feature work inside these
patches. `app/main.py` must shrink until it only wires the app together.

- [x] `app/source_sandbox.py` — source-root validation, Docker mounts/env
- [x] `app/git_tools.py` — HEAD, scoped changed files, diff payload, undo
- [x] `app/payloads.py` — SELECT constants, `*_to_dict`, payload builders, settings helpers
- [x] `app/context_packet.py` — context meter/packet and section builders
- [x] `app/runtime_bridge.py` — runtime start/execute/finalize, event ingest,
      tool harvest, syntax check, token-refresh helpers
- [x] **Routers by domain** (done 2026-12-27): split the 85 routes inside `create_app`
      (~1850 lines) into `APIRouter` modules under `app/routes/` —
      `settings.py`, `projects.py`, `chats.py`, `runs.py`, `goals.py`,
      `everyday.py`, `memory.py`, `telegram.py`, `workflows.py` — wired via
      `app.state` dependencies (db_path, workspace_root, allowed_source_roots,
      runtime command). Done: 10 route modules; `create_app` is 70 lines and
      `main.py` is 488 lines total (app factory + middleware + module-level
      helpers: token-refresh monitor, workspace-tree util, project-roots
      normalizer). Original target: `create_app` ≤ 300 lines, `main.py` owns only
      app factory, middleware, router registration and startup. Preserve all
      public `app.main` re-exports; full suite green after each router move.
- [x] `shared-ui/app.js` split (done 2026-12-27): 12 `shared-ui/ui/*.js`
      modules (`state`, `projects`, `everyday`, `workspace`, `chat`,
      `console`, `events`, `composer`, `view`, `tree`, `settings`, `boot`)
      in original line order; `app.js` is now a generated exact
      concatenation (`scripts/build_app_js.py`) so all linear-slicing
      tests, the symbol index and `/app.js` keep working unchanged.
      Freshness enforced by `tests/test_app_js_fresh.py`, the pre-commit
      hook (rebuild+stage) and `verify_dev.sh --check`; `node --check`
      covers every module. Plain scripts, no build step, no test edits.
      Domain extraction of shared state into modules remains a follow-up
      (needs object refs instead of closure `let` bindings).
- [x] `tests/test_api.py` (was 3450 lines) split by domain with shared
      `tests/conftest.py` (`make_client`, `wait_for_run_status`, `_any_project`,
      `_make_runtime_state_db`) — done 2026-12-27: 19 `test_api_*.py` modules,
      importers repointed to `tests.conftest`, 332 passed.

Acceptance per slice: `pytest -q` green, `verify_dev.sh --http-smoke` PASS,
CODE_INDEX + doc refresh regenerated, snapshot taken, commit. Never move a
router and change its behaviour in the same patch.

## CI gate with approval (variant B) — added 2026-12-27

Replace the manual push→deploy sequence with an automated gated pipeline.
GitHub `main` stays the source of truth; Live stays a pinned checkout.

1. **Push to `main` triggers CI** (GitHub Actions): run
   `scripts/verify_dev.sh --http-smoke` in a clean checkout. Red build =
   nothing deploys, ever.
2. **Every push notification carries a one-sentence change summary.**
   One sentence is enough — what changed and why it matters, e.g.
   *"fix: stale hydrate responses wiped the selected chat, causing
   duplicate chats"*. No push reaches the notification without it
   (the commit message's first line serves as the summary; CI fails on
   an empty/boilerplate first line).
3. **PASS → approval step** (GitHub Environment `live`, required
   reviewer = Filip). One click; never auto-deploy on green alone.
4. **Approved → deploy:** `scripts/deploy_live.sh` from the exact CI
   commit (DB backup + health check are already inside it) + post-deploy
   smoke (`/health`, `/`, `/app.js`).
5. **Runner:** self-hosted on the home server initially (only machine
   with Tailscale access). At public release: test jobs move to
   GitHub-hosted runners so fork PRs never touch this server; deploy
   keeps the self-hosted runner behind the approval gate.

**Acceptance:** a push with failing tests reaches zero Live state
changes; a green push blocks at approval until clicked; the approval
notification states the change in one sentence; Live HEAD equals the
approved commit.

## Critical tier list — review 2026-12-27 (post-refactor + first field bugs)

Honest triage from three seats: developer, user, critic. S = solid,
C = usable with friction, D = broken/missing — decides order, not effort.

**S — keep, this is the foundation**
- **Verification discipline:** 332-test suite + `verify_dev.sh --http-smoke`
  (isolated DB/workspace + HTTP smoke). It caught nothing false today and
  everything real. Never weaken it.
- **Dev/Live separation:** guarded `deploy_live.sh` with DB backup + health
  check. Field-tested twice today, both clean.
- **Context engine:** XS/S/M/L tiers, meter, packet, retrieval — the
  retrieval/routing work is ahead of most small-team products.

**A — works, minor gaps**
- **Backend modularity:** routers-by-domain done; `create_app` = 70 lines.
  Remaining: `tests/test_api.py` (3450 lines) split.
- **Git vocabulary:** commit/push/deploy are distinct and documented.
- **Self-healing docs:** pre-commit hook auto-refreshes indexes.

**B — usable, friction (user feels it weekly)**
- **`shared-ui/app.js` = one 2340-line IIFE.** The clone-chase today was a
  consequence: chat state, hydrate, console, settings share one closure with
  no module boundaries. Split per refactor track (`ui/*.js`) — this is now
  a correctness argument, not aesthetics.
- **Run continuity:** `input.md` has the current prompt, not the chat
  transcript (roadmap P2.2) — every follow-up run re-explains context.
- **Tool telemetry lies:** `tool_count=0` during real tool use (P2.4) —
  the Agent Console cannot be trusted as an audit trail.
- **Terminal is a tail, not a shell** (P1); **composer `+` unwired** (P3).
- **polish-backlog staleness:** empty states, mobile layout, run-status
  language — real but deliberately parked behind roadmap P0–P2.

**C — does not work for its purpose**
- **No app-level auth** (P0.4). Localhost+Tailscale is the only door. This
  alone blocks any public exposure.
- **VS Code button is cosmetic:** `vscode://file/` opens a path on the
  *viewer's* machine (P1.7). Feels integrated, integrates nothing.
- **No CI:** pushes are tested only when someone remembers to run tests.
  Variant B (above) fixes this.
- **Diff/HEAD resolve from the Live checkout, not the source repo** (P1.3) —
  the Diff panel shows the wrong repository's state for source-root runs.

**D — doesn't exist yet**
- **Recovery for deletes:** no trash/restore; recovery = DB backup (P0.3).
- **Interactive codebase MAP** (P3.2): static preview, not an explorer.
- **Model/provider visibility in UI** (P2.4): runtime runs through the
  `helmdev` profile; the UI never shows which model answered.

**Critical path to "dependable" (nothing else before these):**
`auth (P0.4) → CI gate with approval (variant B) → recovery (P0.3) →
trustworthy telemetry (P2.4) → source-root diff (P1.3)`. Everything in B/C/D
tiers below that line is convenience, and convenience does not ship first.

## Usability audit — "Helm na skutočné programovanie" (2026-12-27)

Question: can Helm replace (or sit beside) VS Code + terminal for real
coding sessions? Audited against a concrete flow: open repo → read file →
run code → see diff → commit → push. Every claim below verified in the
running Dev instance or in code, not from docs.

**Verdict: not yet. Helm today is an *agent console with a file tree*, not
an IDE.** The agent loop, context engine, shell, diff and telemetry are
real; the *human* coding loop (read → edit → verify → commit) has no
in-app surface — it bounces to VS Code at every step.

### What already works for real coding
- Interactive shell in source root (P1.8, done today), sandboxed.
- File tree reads the actual source_root (`/api/workspace/tree` with
  source-root resolution), rescan, folder expansion.
- Diff panel resolves against source_root (`scope=project_source_root`),
  undo run patch exists.
- Run completion extracts real test lines (`_extract_test_results`,
  deterministic), stop endpoint kills the child process.
- Context tiers + override, run continuity transcript, telemetry harvest.

### Gap list — ordered by what blocks "use Helm to program" first

**G1. No file reading.** DONE 2026-12-28: `GET /api/files/content`
(source-root gated, path-escape + symlink + binary + 1MB caps, 6 tests)
+ Monaco viewer (VS Code editor core, MIT, vendored under
`shared-ui/vendor/monaco`, AMD loader, no bundler) as the FILE workspace
tab. Tree file click opens it read-only; VS Code link moved into the
viewer toolbar as an escape hatch. M2 flips `readOnly` off + save.

**G2. No file editing.** DONE 2026-12-28: `PUT /api/files/content`
saves with the same gate as the read endpoint plus a mtime conflict
_guard_ — 409 + no overwrite when the file changed on disk since it
was opened (atomic tmp-file replace, 5 tests). Monaco flips editable:
Ctrl+S or the Save button, dirty/saved/error badge states, git chip
refreshes after save. Note: mtime travels as a STRING because nanosec
mtimes exceed JS JSON.parse int64 precision — returning an int makes
every save silently 409.

**G3. Run results are buried.** DONE 2026-12-28: the console PROGRESS
box now renders a first-class completion card for finished runs —
status chip (✓/✗), error line, tests line, changed-files list, summary
text and a `Diff ▸` button that opens the diff tab; fed by the existing
`GET /api/runs/{id}/summary` (no backend change). Roadmap #17 display
half is covered; the run still does not print the exact test command
itself.

**G4. No source-tree status.** DONE 2026-12-28: `GET
/api/files/git-status` (branch + modified/staged/untracked counts via
`git status --porcelain`, fail-soft `available:false` outside a work
tree; 3 tests) renders a chip under the tree root — `⑂ main · ~7`
green when clean, yellow when dirty, full counts in tooltip. Roadmap
#9/#10 display side now has a home in the UI.

**G5. No search.** DONE 2026-12-28: `GET /api/files/search?q=` runs
literal grep inside the gated root (`rg` when on PATH, `grep -rIn`
fallback, 5s timeout, path re-verified per hit, limit 1–200; 4 tests).
UI: search box in the Open folder card — Enter runs, 350ms debounce
while typing, Escape clears; hits render as `path:line + snippet` and
each opens the G1 viewer. Verified end-to-end in Dev.

**G6. Model/provider invisible.** PARTIAL 2026-12-28: `GET
/api/runtime/model` reads `model.default`/`model.provider` from the
helmdev profile (never keys/base_url; fail-soft; 3 tests) and a console
chip shows `auto/best-free` with provider in the tooltip. Full answer
does not exist yet: the child runtime never reports which concrete model
actually served a run (runs.model/provider columns exist but are never
written), so the chip shows the configured route, not the per-run model.
Closing that needs the runtime to emit it — roadmap #15 remains open.

**G11. Undo reverses unrelated edits (field bug 2026-12-28).** Fixed
two-part. (1) Whole-run undo now **refuses** (409) when commits landed
after the run — reversing base..worktree wiped ten commits from the
working tree in the field (restored from HEAD). (2) Per-file revert
`POST /api/runs/{id}/revert-file` = `git checkout HEAD -- path`:
returns ONE file to HEAD, never touches other files or commits
(path-escape 400, untracked 409; 3 tests). The diff feed renders a
`↺` button per changed file with confirm; uncommitted edits to that
file are dropped by design — that is what revert means.

**G7. Verification loop external.** Tests run inside the agent's sandbox
or the user's shell — fine, but nothing ties "this run" to "these test
results" visually (G3 covers the display half).

**G12. First field coding run (run 27, 2026-12-28) — FIXED 2026-12-28.**
Filip ran a real UI task ("premenovať quest na tasks, presunúť dole") in
the runtime to test Helm as an IDE. The agent DID finish the task (rename
complete, 84 tests pass, committed as `82dae66`) but the run LOOKED
stuck: 19.8 min, 733 API calls, 41 search_files. Three root causes, all
fixed in the same patch:
1. Console frozen — `startLiveProgressPolling()` shipped as an empty stub
   since M26 (`cf0b600`), so events were fetched once and never again.
   Body restored (2.5 s interval, guards against stacking with the
   runtime poll). Regression test pins `setInterval` in the body.
2. Stop left the run `running` forever — `stop_run_process` relies on the
   in-memory `_active_processes` dict, which uvicorn `--reload` wipes on
   ANY repo edit (including the agent's own edits). Fix: pidfile written
   at spawn (`/tmp/helm-runtime-{id}.pid`, cmdline-verified before kill),
   and the stop endpoint itself always finalises status='cancelled'.
   Run 27's row repaired by hand.
3. Retrieval fed the agent the GENERATED `shared-ui/app.js` bundle —
   7 of 8 chunks pointed at a 145 kB concatenation whose line numbers
   match no file on disk, which is why it grepped instead of editing.
   `HYBRID_RETRIEVAL_PATHS` now globs `shared-ui/ui/*.js`; the bundle is
   excluded. Verified: 0 bundle chunks in retrieval.
Latency was normal (median 3.4 s/API call); the time went to the grep
loop. Re-run the same task to measure the improvement.

**G13. 409 after every stop (field bug 2026-12-28 20:01) — FIXED.**
Stopping run 27 killed the runtime worker before `_restore_profile_config`
could run, so per-run `docker_volumes`/`docker_env`/`cwd` stayed in
`~/.hermes/profiles/helmdev-sandbox/config.yaml`; the strict readiness
gate then 409'd EVERY future run-loop ("Runtime is blocked … Docker
sandbox is verified"). Fixed in `0141d3d`: `heal_source_root_sandbox_profile`
removes only run-marked leftovers (volumes with `/runs/`, env with
`HELM_RUN_ID`, cwd → auto) and `sandbox_ready_with_heal` is used by both
gates (runtime start + terminal). Also fixed: `core.py` SSE generator
missing `import asyncio` (NameError on every disconnect). Verified E2E:
run-loop 201 with runtime started, stop → 202 cancelled, profile stays
ready. The same "killed worker skips its finally" class applies to any
restore-on-exit logic — prefer a self-healing check at the gate.

**G14. Run-30 field audit (2026-12-28 20:35) — FIXED 2026-12-28.**
Second field run: "vymaz všetky modré nápisy pod Agent Console". Finished
clean in 3m39s (5.5x faster than run 27's 19m48s after G12). Audit found:
1. **stop killed the SERVICE** — `Popen` without `start_new_session` put
 the runtime in uvicorn's process group; stop's `killpg` SIGTERMed the
 group, uvicorn died at 20:19:00 (1s after the stop click), shutdown
 hung 90s on open connections, systemd restarted at 20:20:35 — that is
 why Filip's page froze and needed a reload. Fixed: own session at
 spawn + own-group guard in both kill paths (`b7f615e`).
2. **UI_INDEX.md lied** — pointed at the generated `app.js` and 6
 functions deleted in M26; the run spent 26 list-directory calls
 hunting dead owners. Rewritten as a true `ui/*.js` module map;
 `test_ui_index_truth.py` pins symbol existence (`5d5d6df`).
3. **`.git` mounted ro** — both field runs ended "commit neprešiel" and
 needed a manual parent commit. Now mounted rw.
4. **`--reload` watched the whole repo** — agent test edits bounced the
 dev server twice mid-session (20:38, 20:49). Unit narrowed to
 `--reload-dir <repo>/app`.
Still open: the agent's commit attempt fails AFTER tests pass if its own
prompt says so — consider auto-commit in the run contract (Filip's
approval needed); `ui/*.js` below 400 lines stay out of the symbol
index (only boot.js/console.js qualify).

**G15. A/B benchmark vs Helm agent (2026-12-29) — task #20, FIXED parity.**
Bob did roadmap #20 in 8m29s (15 API calls, 2.17M in / 8.5k out); the
runtime agent did the same task in 5m42s (34 calls, 1.39M in / 11.9k
out) with an equivalent design (same localStorage keys, same choke
points) — but its commit failed one host test because the SANDBOX
environment differed from CI:
1. Image `m28-1` (2026-10-30) predated `pyyaml` + `pytest-asyncio` in
   requirements → 5 tests failed in EVERY runtime run and tripped the
   review gate on clean code. `scripts/sandbox/Dockerfile` now layers
   `requirements*.txt` on the existing image; rebuilt in place.
   Sandbox suite: 7 failed → **0 failed (394 passed)** (`c6abc56`).
2. `TerminalSessionManager.stop()` ran `docker rm` unconditionally →
   FileNotFoundError with no docker CLI in the sandbox. Fail-soft now.
3. `sync_shared_ui.py` used `Path.home()` (=/ under the sandbox's HOME)
   → mirror missing → run's sync step failed. Mirror path overridable
   via `HELM_UI_MIRROR_ROOT` + runtime mounts the host mirror at the
   HOME=-relative location.
Verdict vs Claude Code class: architecture parity is real (context
engine, sandbox, tests, CI), but Helm's edge is the live IDE + run
telemetry; its gaps are review-loop ergonomics and per-run model
visibility (G6 partial). See the competition gap list below.

### Milestone: "Skutočné používanie" (M-P1)

Goal: a full human coding session happens inside Helm without opening VS
Code for reading; writing may still use VS Code for M1.

Pre-work (already done, keeps the foundation): S-tier verification,
routers/modules split, run continuity, telemetry, shell, `+` intake,
left-panel rail.

Ordered list — each item is its own slice with tests:

1. **G1 file viewer** — endpoint + tree click opens read-only pane.
2. **G3 completion card** — exit code, test line, files, diff link.
3. **G4 git chip** — branch + dirty state on tree root.
4. **G5 search** — rg-backed endpoint + results → viewer.
5. **G6 model chip** — provider/model in console subline.
6. **G2 editor** — DONE 2026-12-28 (pulled forward from M2): save
   endpoint + conflict guard, Monaco editable, Ctrl+S. VS Code link
   stays as an alternative, not the only path.
7. **Bottom shell panel** — DONE 2026-12-28 (field request): the SHELL
   workspace tab became a docked bottom panel above the composer
   (VS Code style). Toggle = SHELL button or Ctrl+`, close ✕ keeps the
   session running, state persists in localStorage. The center pane
   lost its shell stage view; `setWorkspaceView` whitelist no longer
   contains `shell`. Follow-up (same day): composer moved INSIDE the
   CHAT view (not permanently below), and a full-width status bar
   spans all three panels at the very bottom (Shell/Chat/Map icons +
   model chip + branch). The shell panel docks between the composer
   and the status bar. Narrow-center pitfall: fixed-height input row +
   hardcoded 132px context pill squeezed the textarea to 84px, wrapped
   the placeholder and overflowed — fixed with flex-wrap bar,
   `flex-basis 180px` textarea, shrinkable pill, `min-height` row.
8. **Tree file ops** — DONE 2026-12-28 (field request): `POST
   /api/files/ops` (create_file / create_dir / delete) with the same
   source-root + escape gating as the viewer (4 tests: traversal,
   absolute, symlink escape, .git protected). UI: `+ súbor` /
   `+ priečinok` toolbar (create opens the file in the viewer) and a
   per-row `✕` delete (confirm first, dirs recursive like VS Code,
   git chip refreshes after).
9. **Per-file revert + undo guard** — DONE 2026-12-28 (G11, see gap
   list): whole-run undo refuses when commits landed later; `↺` per
   diff file returns exactly one file to HEAD.

Exit criteria (definition of done for M-P1): open repo, read any file,
search a symbol, run the agent, see exact test results + diff + branch,
commit via shell — all in Helm, zero forced VS Code detours for reading.

## Competition gap list — "Helm vs Claude Code class" (2026-12-29, Bob)

Where Helm already matches the big names: sandboxed execution, context
engine with tiers + retrieval, test discipline (host + sandbox suite),
CI gate with approval, live IDE surface (tree/editor/shell/diff/review).
What a Claude Code / Cursor user gets that Helm does not, ordered by
what unblocks "daily driver" first:

**C1. Review gate ergonomics (biggest workflow hole) — DONE 2026-12-29
(`d00488a`).** A run that fails
its own review sits in `review` with `needs_attention=1` and NO auto
path — run 32 waited 31 minutes until a human clicked approve, and the
reason text ("8 failing test(s)") cannot distinguish "my change broke
it" from "environment differs from CI" (the G15 case). Implemented:
gate attaches `attention_details` (failing test names from pytest's
short summary, run-scoped changed files, `failures_look_preexisting`
verdict — deterministic regex+git, conservative when unknown) served by
`/stages` + `/api/runs/needs-attention` + SSE; the G3 completion card
renders Gate/Zlyhali/Zmenené rows plus a Schváliť button (approve →
clears gate state, E2E verified in browser). Scope note: no automatic
re-run on a clean HEAD — evidence only; approve stays human.

**C3. Plan-then-execute visibility — DONE 2026-12-29 (this commit).**
Runs have `input→plan→execute→
review→final_output` stages but the plan artifact is not shown as a
live checklist (Claude Code shows todo checkpoints as it works).
Implemented: `plan.md` seeds as a checkbox template with instructions to
tick `- [x]` live; the console progress panel re-reads the artifact on
every refresh (2.5 s, run-id staleness guarded) and renders
`Plán n/m` with ✓/○ rows; proven end-to-end in the Dev browser
(2/4 rendering, ticking respected). Turns "trust me, working" into
inspectable progress.

**C4. Sub-agents / parallel work.** One runtime process does everything.
Claude Code spawns subagents for parallel exploration; Helm's token
profile showed 2.17M input tokens for a single-context session. A
read-only "scout" child (retrieval questions, returns file+line
answers) keeps the main context small and is the natural next step of
the existing hybrid retriever.

**C5. MCP/tool extensibility.** Hermes has native MCP; the runtime
bridge forwards only `file,terminal`. Exposing MCP servers (issue
trackers, browsers, databases) to the child would close the "no web,
no skills" parity gap (P2.4) without writing integrations.

**C6. Session cost dashboard — DONE 2026-12-29.** Tokens are logged per
API call but never surfaced. Implemented: `GET /api/runs/{id}/stages`
now carries a `usage` block read fail-soft from the runtime's own
Hermes state.db sessions row (exact `cwd == artifact_path` match, same
rule as the tool harvest; `app/routes/runs.py::_run_usage`), and the
G3 completion card renders `Tokeny: in/out/cache`. A dollar figure is
shown ONLY when Hermes priced the session (`cost_status` known) — every
session today is `cost_status='unknown'` with `estimated_cost_usd=0.0`,
so the card reports `cost_known:false` and invents no $ number.
Verified: 6 focused tests + full suite 419→421 passed; live API for run
33 returns the real counts (56.3k in / 45.7k out / 1550.3k cache) and
the card shows them in the Dev browser.

**C7. Non-negotiable for any public claim: auth (P0.4).** Still
localhost+Tailscale only. Nothing else in C1–C6 matters for any
exposure beyond Filip's tailnet.

Do-not-do list (parity traps): no web IDE multi-user story, no cloud
sync, no plugin marketplace — the differentiator is ONE person's full
loop (Telegram + live IDE + runtime) working reliably, which C1–C3
finish.

## Execution rule

Do not implement the whole roadmap in one patch. Start with P0 safety/recovery, then P1 source-root/Git integration; create a bite-sized TDD implementation plan for each phase, verify it in Dev, and deploy only when Filip explicitly requests it. The first practical milestone should be **P0.1/P1.1: safe persistent source-root support**.
