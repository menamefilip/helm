# Agent Console Basic / Expert plan

## Archived status — not an active roadmap

M26 Basic/Expert simplification is complete. The filters and role-lane grouping below were an older M28 candidate, superseded by the current Helm Live IDE roadmap. Current priorities and sequencing live only in `docs/HELM_LIVE_IDE_ROADMAP.md`. Revisit this proposal only if it supports an IDE acceptance criterion and is deliberately reprioritized.

## Goal

Reduce right-panel noise while preserving power-user observability. The same Agent Console can switch between:

- **Basic** — simple run status, context packet, result/verification, artifacts, approvals, and controls.
- **Expert** — agent observability: safe Thinking summaries, grouped Tool Calls, and detail drawer.

## Current UI change

- Header now has a Basic / Expert toggle persisted in `localStorage` as `helm-console-mode`.
- Basic hides expert-only thinking panel.
- Expert hides Basic-only current/context/artifact identity blocks and prioritizes Thinking + Tool Calls + event detail.
- Thinking uses safe summary events (`thought_summary`, `reasoning_summary`, `plan_note`), not raw chain-of-thought.

## Deferred ideas

Possible polish: add Thinking / Tools / Contracts / Results filters and compact lane grouping for planner/executor/reviewer/verifier events. This is not the next implementation step.
