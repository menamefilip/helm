# Helm Roadmap

<!-- HELM_ROADMAP_STATE completed=M26 active=M27 -->

Last updated: 2026-10-18 UTC

## Product goal

**Helm = Filip's local personal AI operating system**: web UI, Telegram read-sync/reporting, project workspaces, Bob/Hermes runtime, review gates, goals, memory, TEAM workflows, and safe practical autonomy.

## Verified milestone status

- **M0–M23:** foundation, workspace, personal OS, runtime/coding layers, and the Dev/Live split — complete or historically removed where noted in the detailed roadmap.
- **M24 — Responsive layout:** complete (commit `7da9066`).
- **M25 — Per-project workspace tree and project-switch console reset:** complete (commit `a7541c7`).
- **M26 — Agent Console minimization:** complete (HEAD `cf0b600`).

## Active focus — M27: safe project lifecycle and release-path recovery

**Status: implementation in Dev; not yet released to Live.** Close the existing folder-onboarding and post-migration work safely before adding another feature.

1. Delete project-linked Helm records with a warning that names the data removed; never recursively delete `root_path` or any user files beneath it.
2. Restrict opening existing folders to resolved descendants of the user's home; reject the home root and symlink escapes.
3. Keep Dev as the only code-edit source. Make the deploy script use expanded `$HOME` paths, fetch the committed Dev branch directly, refuse dirty Dev/Live trees, and take a verified SQLite online backup before any deploy.
4. Reconcile the previously uncommitted Dev/Live changes without discarding either tree; run regression tests and Dev-only smoke checks.
5. Refresh generated indexes and the user-facing roadmap mirrors. Deploy to Live only after Dev verification and Filip's explicit approval.
6. Keep `assets/helm-logo.png` versioned with the Dev UI source and sync it with the HTML/CSS/JS; verify `/assets/helm-logo.png` returns 200 on Dev.

**Acceptance:** folder-preservation/path-boundary tests pass; full test suite and JS syntax check pass; Dev health/API checks pass; doc-refresh dry-run reports accurate drift; canonical roadmap and mirrors agree; deploy dry-run resolves paths and refuses dirty trees without changing Live.

## Next product candidate — M28

Agent Console Expert-mode filters (Thinking / Tools / Contracts / Results) and compact planner/executor/reviewer/verifier lane grouping, as proposed in `docs/agent-console-basic-expert-plan.md`. Start only after M27 is verified and the roadmap is re-evaluated against real project state.

## Non-goals before M27 closes

- No large dashboard or broad cosmetic pass.
- No full vector-memory redesign.
- No Live source edits or deployment outside the guarded Dev → Live release path.
