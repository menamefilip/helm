# Helm Token Usage Optimization

Goal: keep Bob/Helm work fast and cheap without losing grounding.

## Problems

1. `Bob-File-Share/index.html` is a large monolithic UI file (~3.7k lines). Agents often need only one section but can accidentally read too much.
2. Some skills are long because they include many historical references and pitfalls. Loading full skill dumps is expensive.
3. `session_search` can return large bookends/windows when broad queries match long technical sessions.
4. Snapshot/diff workflow was noisy; local git now replaces most routine snapshots.

## Rules from now on

### 1. index.html

- Do not read the whole file.
- Use `search_files` for anchors, then `read_file` with bounded offsets.
- Prefer DOM/browser assertions for UI state instead of re-reading the whole HTML.
- Git-tracked source now lives under `shared-ui/`.
- Live target remains `~/ObsidianVault/Bob-File-Share/`.
- Use `docs/UI_INDEX.md` as the first-stop map before opening UI files.
- Use `python scripts/sync_shared_ui.py --check` before/after UI work.
- Default sync direction is `shared-ui/*` -> live Obsidian target.
- Use `python scripts/sync_shared_ui.py --pull` only when the live files were intentionally edited first.
- The old monolith has been split into:
  - `shared-ui/index.html` — HTML shell/markup
  - `shared-ui/styles.css` — styles/layout/theme
  - `shared-ui/app.js` — browser behavior/API/rendering logic
- Future refinement can split `app.js` into `console.js`, `workspace.js`, and API modules once a bundling/import strategy is chosen.

### 2. Skills

- Prefer compact hotpath skills for recurring workflows.
- Long skills should have:
  - short top-level checklist
  - detailed references in linked files
  - only current pitfalls in the main `SKILL.md`
- For Helm work, load the narrowest skill first. Load large reference skills only when needed.
- When a skill grows beyond a quick checklist, split history into `references/` and keep the main skill operational.

### 3. session_search

- Use targeted queries, not broad ones.
- Start with `limit=3` and `sort='newest'` for continuation tasks.
- Scroll only inside the chosen session when more context is required.
- Prefer project docs (`HELM_CONTEXT.md`, `API_INDEX.md`, `FILE_INDEX.md`, `TOKEN_USAGE_OPTIMIZATION.md`) over old chat history when code state matters.
- Use session history for intent/decisions, not current file truth.

### 4. Git over snapshots

- Routine work: use `git status`, `git diff`, commits, and branches.
- Snapshot only before risky cross-root changes, destructive cleanup, or shared UI changes that touch files outside the repo.
- Keep only the last few snapshots unless Filip asks otherwise.

## Archived proposals — not current next steps

These ideas came from an earlier context-optimization pass; they are not active milestones. The current priority order is only in `docs/HELM_LIVE_IDE_ROADMAP.md`. Revisit a proposal below only if it supports an acceptance criterion there.

1. Create `docs/UI_INDEX.md` for current monolithic `index.html` line/section map.
2. Refactor shared UI source into smaller files under repo control and copy/build to `~/ObsidianVault/Bob-File-Share/index.html`.
3. Create compact Helm hotpath skill for routine Helm UI/backend work, moving long historical details into references.
4. Add a small `scripts/git_safe_checkpoint.py` helper:
   - show status/diff summary
   - run tests if requested
   - commit with a milestone message
   - optionally create snapshot only for risky changes.
