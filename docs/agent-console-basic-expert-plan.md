# Agent Console Basic / Expert plan

## Roadmap status

M26 Basic/Expert simplification is complete. The filters and role-lane grouping below are a **M28 candidate** after M27 project-folder safety and Dev/Live release-path hardening; do not start it before M27 closes.

## Goal

Reduce right-panel noise while preserving power-user observability. The same Agent Console can switch between:

- **Basic** — simple run status, context packet, result/verification, artifacts, approvals, and controls.
- **Expert** — agent observability: safe Thinking summaries, grouped Tool Calls, and detail drawer.

## Current UI change

- Header now has a Basic / Expert toggle persisted in `localStorage` as `helm-console-mode`.
- Basic hides expert-only thinking panel.
- Expert hides Basic-only current/context/artifact identity blocks and prioritizes Thinking + Tool Calls + event detail.
- Thinking uses safe summary events (`thought_summary`, `reasoning_summary`, `plan_note`), not raw chain-of-thought.

## Next implementation step

If Filip likes this direction, next milestone should make Expert richer with filters: Thinking / Tools / Contracts / Results, plus compact lane grouping for planner/executor/reviewer/verifier events.
