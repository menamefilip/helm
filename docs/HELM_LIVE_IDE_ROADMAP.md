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
- **IDE interaction (P1.2/P3.3):** Terminal is a stdout/stderr tail, not an interactive shell. The VS Code action uses client-side `vscode://file/`, not remote server access. MAP is a static preview, not a functional code explorer.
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
8. **Provide a real interactive terminal for the selected source root.** The current Terminal tab only tails run stdout/stderr. Add a deliberate command-entry/terminal surface with visible CWD, cancellation, timeout, output limits, and the P0 path/approval policy.

**P1 acceptance:** selecting `Helm Dev` shows the actual Dev repository; terminal/editor CWD is the Dev repo; relative paths work there; source root survives restart; Live checkout and both DB/workspace roots remain separate.

### P1 — Make Git/change reporting target the source repository

9. **Use project `source_root` for Git metadata.** Capture the Dev source HEAD at run start; compute changed files/status/diff against that repository, not `Path(__file__)` in the Live checkout.
10. **Show reviewable change state.** Distinguish modified, staged, untracked, and committed changes; label the repository and base SHA. Ensure the Agent Console Diff panel shows Dev source changes and never implies a run-scoped diff if it is repo-wide.
11. **Preserve the agreed release vocabulary.** A local Dev commit, GitHub push, and guarded Live deploy remain distinct. Never auto-commit, push, or deploy as a side effect of a coding run.

**P1 acceptance:** a scratch source edit appears in Dev `git status` and the Live IDE Diff panel, but not in the Live app checkout; the run baseline is the Dev repo HEAD; push/deploy still require separate intent/approval.

### P2 — Ground coding runs in Dev and preserve useful continuity

12. **Point retrieval and code maps at `source_root`.** Load Dev `HELM_CONTEXT`, `HELM_SYSTEM_MAP`, `FILE_INDEX`, `API_INDEX`, symbol index, and targeted code chunks from Dev. Keep Live workspace policies/artifacts separate. Do not silently retrieve stale Live code when the task targets Dev.
13. **Improve multi-turn continuity.** The runtime input builder currently centers on the current prompt, project `CONTEXT.md`, selected context chunks/contracts, and recent run summaries; it does not include the whole visible chat transcript. Add a bounded recent-message/session handoff or explicitly summarize decisions into project context.
14. **Make context controls understandable.** Show the chosen XS/S/M/L tier and truncation; let Filip override the tier per run. Keep large repositories on demand rather than pretending the whole repo is in context.
15. **Show the actual model/provider and runtime limits.** The child uses the separate `helmdev` profile; expose model/provider/fallback, quota waits, and the run timeout. The UI currently does not provide a model picker or dependable provider visibility.

**P2 acceptance:** a fresh run can locate Dev code without relying on Telegram history, a follow-up run retains relevant decisions, truncation/provider/timeouts are visible, and all injected source paths are verifiably from Dev.

### P2 — Make runtime activity and verification trustworthy

16. **Fix tool-event telemetry.** Reconcile Hermes `state.db` tool-call rows with Helm `run_events`; the Agent Console/API must show actual tool calls and correct counts. The 2026-10-26 smoke returned exact scratch-file contents while Helm reported `tool_count=0`.
17. **Surface test results and changed files.** At completion, report exact command, exit code, test result, target repo, and diff. Do not mark clean success solely because the model returned a final message.
18. **Support cancel/retry/resume clearly.** Show whether the run is executing, waiting for provider quota, needs review, or finished; cancellation must terminate the child process and preserve artifacts.

**P2 acceptance:** the same real runtime call appears in the Agent Console and run API, test output is available and bounded, and failures/timeouts cannot appear as verified completion.

### P3 — Convenience and parity

19. **Add file intake.** Implement the composer `+` control for attachments/drop files; the current composer is text-only and the `+` control has no upload handler.
20. **Persist workspace selection and mode.** Keep `Helm Dev` selected across reloads and allow an intentional chat/project mode choice; today the project is `sideproject` and the state API defaults to the first project in the selected mode.
21. **Add a functional codebase map.** The current MAP tab is a static preview, not a repository explorer.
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
- [ ] `shared-ui/app.js` (2270 lines) split after backend routers:
      `ui/state.js`, `ui/projects.js`, `ui/chat.js`, `ui/console.js`,
      `ui/events.js`, `ui/settings.js`, `ui/everyday.js`, `ui/tree.js`,
      `ui/boot.js` — plain scripts first, no build step.
- [ ] `tests/test_api.py` (3448 lines) split by domain with shared
      `tests/conftest.py` (`make_client`, `wait_for_run_status`).

Acceptance per slice: `pytest -q` green, `verify_dev.sh --http-smoke` PASS,
CODE_INDEX + doc refresh regenerated, snapshot taken, commit. Never move a
router and change its behaviour in the same patch.

## Execution rule

Do not implement the whole roadmap in one patch. Start with P0 safety/recovery, then P1 source-root/Git integration; create a bite-sized TDD implementation plan for each phase, verify it in Dev, and deploy only when Filip explicitly requests it. The first practical milestone should be **P0.1/P1.1: safe persistent source-root support**.
