# Helm Polish Backlog

> Historical backlog snapshot (last updated 2026-06-07), not current task triage. Use `docs/HELM_LIVE_IDE_ROADMAP.md` for the active priority order; pull an old polish item only if it blocks a roadmap acceptance criterion.

Last updated: 2026-06-07 UTC

Purpose: keep cosmetic/UX improvements visible without letting them derail M13-light–M15. Pull from this backlog when a polish issue blocks usability or safety; otherwise continue milestone work.

## Priority P0 — blocks reliable use

- **Runtime progress feedback**
  - Problem: real `hermes -z` may produce no stdout until completion; UI can look stuck.
  - Desired: show “runtime running, timeout 900s” plus elapsed timer and latest event heartbeat.
  - Related: avoid false failure perception during long runs.

- **Safety state clarity**
  - Problem class: Safety ON/OFF must never display misleading approval text.
  - Desired: every run header shows explicit `Safety ON: approval required` or `Safety OFF: runtime approval bypassed`.
  - Current fix exists; keep regression tests.

- **Context bloat guardrails**
  - Desired: context meter warns at thresholds, e.g. 50/75/90%.
  - Future tie-in: M13-light context packet.

## Priority P1 — high usability

- **Console drag affordance**
  - Current: console can collapse to edge, resizer remains.
  - Improve: make edge handle visually discoverable but not annoying.
  - Optional: keyboard accessibility for resizer (`role=separator`, arrow keys).

- **Project Workspace compact mode**
  - Current: cleaner after scrollbar pass.
  - Improve: card layout density, better empty states, less vertical space when no goals/tasks/files.

- **Today/Inbox flow polish**
  - Add keyboard submit for quick capture.
  - Add one-click move Inbox → Today.
  - Add “done” affordance without opening full edit form.

- **Run status language**
  - Current technical terms are useful but sometimes noisy.
  - Improve Slovak user-facing labels while preserving technical details in tooltips/details.

- **Mobile/tablet layout**
  - Current primary target is desktop web.
  - Later: responsive layout with collapsible left/right panels.

## Priority P2 — nice to have

- **Theme refinement**
  - polish colors, spacing, shadows, typography consistency.
  - Reduce overuse of glows.

- **Animations/transitions**
  - smooth panel collapse/expand.
  - subtle run event animation.

- **Artifact editor experience**
  - markdown preview toggle.
  - unsaved changes warning.
  - larger editor mode.

- **Console event filtering**
  - filter by stage, approval, runtime, artifact.
  - search events.

- **Workspace tree/file browser**
  - better display of pinned files.
  - open file/artifact in center panel.

## Known UX principles

- Daily workflow must stay lightweight.
- Project Workspace is for serious multi-day project context, not every tiny task.
- Agent Console can be technical, but failure states must be plain and actionable.
- Telegram should mostly report/notify; Helm web is the main build/work UI after M9+.
- Do not add a new panel unless it replaces complexity somewhere else.

## Candidate polish batch after M13-light

After M13-light Context Engine MVP, do a focused polish pass only if it improves daily use or context clarity:

1. Context packet/debug display near context meter.
2. Goal/Daily UI spacing.
3. Today capture keyboard behavior.
4. Console edge handle discoverability.
5. Empty states for goals/daily plan.
6. One browser screenshot review.
