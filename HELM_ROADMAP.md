# Helm Roadmap

<!-- HELM_ROADMAP_STATE completed=M27 active=none -->

Last updated: 2026-10-25 UTC

## Product goal

**Helm = Filip's local personal AI operating system**: web UI, Telegram read-sync/reporting, project workspaces, Bob/Hermes runtime, review gates, goals, memory, TEAM workflows, and safe practical autonomy.

## Verified milestone status

- **M0–M23:** foundation, workspace, personal OS, runtime/coding layers, and the Dev/Live split — complete or historically removed where noted in the detailed roadmap.
- **M24 — Responsive layout:** complete (commit `7da9066`).
- **M25 — Per-project workspace tree and project-switch console reset:** complete (commit `a7541c7`).
- **M26 — Agent Console minimization:** complete (commit `cf0b600`).
- **M27 — Safe project lifecycle and release-path hardening:** complete and deployed to Live on 2026-10-21 at `b08441f`.

## Completed — M27: safe project lifecycle and release-path hardening

**Status: deployed to Live (8790) on 2026-10-21 at `b08441f`.** The current Dev application source still matches this Live release; the post-release changes are documentation/context only. The guarded deployment created and verified a SQLite online backup; Live `/health` returned HTTP 200.

1. Project deletion removes Helm-linked records but never recursively deletes `root_path` or user files; the UI confirmation names the affected data.
2. Opening existing folders is restricted to resolved descendants of the user's home; the home root and symlink escapes are rejected.
3. The guarded deploy path uses expanded `$HOME` paths, fetches the committed Dev branch, refuses dirty trees, and verifies the online DB backup.
4. The previously uncommitted Live edits were preserved separately before release; they were not merged into the deployment.
5. The tracked Helm logo is served from Live and the Dev/Live UI roots remain separate.

**Verification:** isolated full suite — 300 passed; Dev GET smoke returned 200 for health, home, app.js, and logo; post-deploy Live health returned 200; browser smoke switched to MAP without captured JavaScript errors. The test environment required `pytest-asyncio`, installed only in the temporary verification environment.

## Next focus — Helm bug triage

Filip wants to continue by fixing existing Helm bugs. A 2026-10-25 Dev triage pass reproduced and fixed two responsive shared-UI issues: workspace-path overflow/collision and composer SEND clipping. Four regression tests were added; full Dev verification passed 304 tests, and browser smoke passed at 1280×577 and 1440×900 with no console errors. No Live changes were made. Continue bug triage for newly reported issues; M28 stays deferred.

## Deferred product candidate — M28

Agent Console Expert-mode filters (Thinking / Tools / Contracts / Results) and compact planner/executor/reviewer/verifier lane grouping, as proposed in `docs/agent-console-basic-expert-plan.md`. Defer until bug triage is complete and the roadmap is re-evaluated against real usage.

## Guardrails for next work

- Reproduce bugs and fix them in Dev first; deploy only through `scripts/deploy_live.sh` after verification and explicit approval.
- Defer broad cosmetic work and full vector-memory redesign unless a verified bug or real usage justifies them.
- Keep project deletion and external-send safeguards intact.
