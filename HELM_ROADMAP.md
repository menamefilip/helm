# Helm Roadmap

<!-- HELM_ROADMAP_STATE completed=M27 active=none -->

Last updated: 2026-10-26 UTC

## Product goal

**Helm = Filip's local personal AI operating system**: web UI, Telegram read-sync/reporting, project workspaces, Bob/Hermes runtime, review gates, goals, memory, TEAM workflows, and safe practical autonomy.

## Verified milestone status

- **M0–M23:** foundation, workspace, personal OS, runtime/coding layers, and the Dev/Live split — complete or historically removed where noted in the detailed roadmap.
- **M24 — Responsive layout:** complete (commit `7da9066`).
- **M25 — Per-project workspace tree and project-switch console reset:** complete (commit `a7541c7`).
- **M26 — Agent Console minimization:** complete (commit `cf0b600`).
- **M27 — Safe project lifecycle and release-path hardening:** complete and deployed to Live on 2026-10-21 at `b08441f`.

## Completed — M27: safe project lifecycle and release-path hardening

**Status: base M27 release deployed to Live (8790) on 2026-10-21 at `b08441f`.** The responsive-layout, chat-home/first-prompt, and per-run runtime-toolset follow-up was later promoted in code release `ed8c2f5`. Before the glossary promotion on 2026-10-26, Dev and Live were both read back at `25b64c5` (docs-only follow-up). This glossary update is a separate docs-only promotion; re-read both checkout HEADs after deployment before making current parity claims. The guarded deployment created and verified a SQLite online backup; Live `/health` returned HTTP 200.

1. Project deletion removes Helm-linked records but never recursively deletes `root_path` or user files; the UI confirmation names the affected data.
2. Opening existing folders is restricted to resolved descendants of the user's home; the home root and symlink escapes are rejected.
3. The guarded deploy path uses expanded `$HOME` paths, fetches the committed Dev branch, refuses dirty trees, and verifies the online DB backup.
4. The previously uncommitted Live edits were preserved separately before release; they were not merged into the deployment.
5. The tracked Helm logo is served from Live and the Dev/Live UI roots remain separate.

**Verification:** isolated full suite — 300 passed; Dev GET smoke returned 200 for health, home, app.js, and logo; post-deploy Live health returned 200; browser smoke switched to MAP without captured JavaScript errors. The test environment required `pytest-asyncio`, installed only in the temporary verification environment.

## Next focus — Helm bug triage

Filip wants to continue by fixing existing Helm bugs. A 2026-10-26 Dev triage pass fixed responsive workspace-path/composer overflow and replaced the fake no-chat transcript with a ChatGPT-like welcome. With a project selected, the composer is enabled; the first prompt creates/selects a chat and enters the existing run-loop. Fifteen UI regression checks plus runtime-command tests pass in the isolated Dev suite: 318 tests. Scratch browser smoke verified mode and `+ chat` locks, fallback to the created chat after a simulated state 503, persisted user/assistant messages, completed fake-runtime run, visible reply, and reload to an unselected home. Stale message responses/errors are ignored; `refreshLatestRun()` hydrates `activeRun`; chat creation is single-flight. Empty existing chats say the prompt continues there. The `helmdev` runtime receives per-invocation `file,terminal` toolsets; explicit separated/equals overrides are preserved and custom agents are unchanged. The code-bearing release `ed8c2f5` is deployed. The glossary/context update is docs-only; re-read current checkout HEADs after its guarded promotion. Live DB was backed up, not modified; Dev and Live health returned 200 on 2026-10-26. Continue triage for new reports; M28 stays deferred.

## Deferred product candidate — M28

Agent Console Expert-mode filters (Thinking / Tools / Contracts / Results) and compact planner/executor/reviewer/verifier lane grouping, as proposed in `docs/agent-console-basic-expert-plan.md`. Defer until bug triage is complete and the roadmap is re-evaluated against real usage.

## Guardrails for next work

- Reproduce bugs and fix them in Dev first; deploy only through `scripts/deploy_live.sh` after verification and explicit approval.
- Defer broad cosmetic work and full vector-memory redesign unless a verified bug or real usage justifies them.
- Keep project deletion and external-send safeguards intact.
