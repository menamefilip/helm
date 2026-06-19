# Agent Console Basic / Expert plan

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
