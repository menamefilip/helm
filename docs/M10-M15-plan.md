# Helm M10–M15 Execution Plan

> Historical execution plan (last updated 2026-06-27). Its M14d “next up” recommendation is archival only. The sole current priority and next step are in `docs/HELM_LIVE_IDE_ROADMAP.md`.

> For Bob/Hermes: load `docs/HELM_CONTEXT.md` before implementing this plan. Use Adaptive Router. For implementation milestones use SOLO+CRITIC or TEAM with tests + browser verification.

Last updated: 2026-06-27 UTC

## Goal

Turn Helm from a working AI workspace into Filip's practical personal AI operating system: goals, Telegram continuity, context efficiency, multi-agent work, and persistent project memory.

## Historical recommendation (archived from 2026-06-27)

This was the planned order at the time; it does not describe current priorities.

1. **M14d — Real TEAM execution/spawn bridge** (then next up)
2. **M16+ — Product polish/dashboard/reliability/security**

Reasoning recorded then: M10/M12/M13-light/M14a–M14c/M15a were complete; M14d was the next proposed step. Current priorities are governed only by `docs/HELM_LIVE_IDE_ROADMAP.md`.

---

## M10 — Goal System

**Status:** done as first MVP on 2026-06-07. Keep this section as implementation reference and acceptance baseline for future polish.

### Objective

Represent Filip's hierarchy:

`visions/life direction → outcome goals → weekly goals → daily plan → todos/runs`

### Scope

Add a first useful version, not a huge productivity app.

### Implemented data model

Important implementation decision: Helm already had `project_goals`, so M10 extended the existing goal model instead of creating a disconnected second goal system.

Implemented minimal path:

- Extend `project_goals` with hierarchy fields:
  - `vision_id` nullable
  - `parent_goal_id` nullable self-reference
  - `horizon` with values like `outcome`, `quarter`, `month`, `week`
  - keep existing `project_id`, `title`, `description`, `status`, `target_date`
- Add `goal_visions`:
  - `id`, `title`, `body`, `status`, `created_at`, `updated_at`
- Add `daily_plans`:
  - `id`, `date`, `focus`, `notes`, `created_at`, `updated_at`
- Add `daily_plan_items`:
  - `id`, `daily_plan_id`, `everyday_item_id`, `goal_id`, `title`, `status`, `sort_order`

Alternative if the model needs a cleaner name: migrate/rename `project_goals` into a broader `goals` table in one explicit migration, preserving all existing data. Do not leave both as separate active systems.

### Implemented UI

Added a Goals/Daily layer without overwhelming the current UI:

- Today panel gets a **Daily Focus** block.
- Project Workspace gets a compact **Linked Goals** section.
- Optional future top tab later: `Goals`.

### Acceptance criteria

- Create/list/update outcome goals.
- Create a weekly goal linked to an outcome goal.
- Create/update today's daily focus.
- Link Today/Inbox items to goals.
- Future M13-light/context-meter integration: current context meter counts project context + messages; packet work may add active goals/focus as a compatible context source later.
- Browser smoke: create a goal, create daily focus, link an item, refresh page, data persists.

### Verification

- Add tests for CRUD + linking.
- Add regression test that everyday items still work without goals.
- Browser smoke using temporary DB/root if possible.

---

## M13-light — Context Engine Minimum

**Status:** done as API MVP on 2026-06-07. Keep this section as implementation reference and acceptance baseline.

### Objective

Reduce token/time cost by generating a compact context packet for each chat/run instead of rereading everything.

### Scope

This is not full vector memory yet. Start deterministic and inspectable.

### Implemented API

- Added endpoint: `GET /api/chats/{chat_id}/context-packet`
- Query params: `max_chars`, `include_recent_messages`, `include_runs`, `date`.
- Context packet sections:
  - user/project identity
  - active project context
  - active goals / weekly goal / today's focus
  - latest N messages summary or excerpts
  - recent run metadata/status/excerpts
  - safety/policy notes
  - pinned files list
- Until M15 summary tables exist, M13-light uses compact deterministic run metadata/status/events only. Structured run summaries belong to M15, unless a minimal pre-M15 summary field/table is explicitly added.
- Add endpoint later: `POST /api/runs/{run_id}/summary`

### Files

- Backend: primarily `app/main.py`; no DB migration expected for M13-light unless scope changes.
- Schemas: `app/schemas.py` only if adding explicit request/response/query models.
- UI: `index.html` context display/debug drawer later, not required for API MVP.
- Docs: keep `docs/HELM_CONTEXT.md`, `docs/FILE_INDEX.md`, and `docs/API_INDEX.md` updated

### Acceptance criteria

- Context packet returns deterministic section order.
- Packet stays compact and exposes `char_count`/`max_chars`.
- Packet includes no raw artifact contents by default.
- Runtime prompt can include packet path/summary in a controlled way later.

### Verification

- Unit/API tests for packet with/without goals/runs/project context.
- Test max length/truncation behavior, include flags, invalid date/chat.
- Browser/API smoke confirmed packet is sane for Helm sideproject chat.
- Full suite after implementation: `61 passed`.

---

## M12 — Telegram ↔ Helm Sync

### Objective

Telegram and Helm should feel like two surfaces over one working history.

### Scope

Start with reports and linked run references; avoid trying to mirror every Telegram message immediately.

### Phased approach

1. **M12a — Run report delivery**
   - Send run summary/report to Telegram after important Helm runs.
   - Include status, artifact path/link, next action.
2. **M12b — Telegram-created capture**
   - Telegram quick messages can create Everyday Inbox items.
3. **M12c — Chat continuity**
   - Link Telegram chat messages to Helm chats when explicitly routed.

### Acceptance criteria

- From Helm run, Bob can deliver concise Telegram report.
- Telegram quick capture creates an everyday item visible in Helm.
- No accidental cross-topic/thread delivery.
- External messaging actions respect Filip's preference: ask before external action unless explicitly requested.

### Verification

- Use send target listing only when needed for non-home targets.
- Test local DB insertion for captured items.
- Manual Telegram smoke for one explicit report/capture.

---

## M11 — Tutor AI System

**Status:** historical/removed from live Helm after M11a/M11b experiments. Keep this section only as reference; it is not an active implementation target unless Filip explicitly reopens tutor work.

Live state as of 2026-06-27:

- No `app/tutor_policy.py`.
- No live `/api/tutor/classify`; tests may still assert this route returns 404.
- No LEARN-mode tutor gate in UI.
- No tutor workflow/contract injection and no `tutor_workflow_initialized` live event.
- Learning-mode run creation follows the normal run path and records standard run/workflow/runtime-contract events.
- Filip's school-output rule remains a user-level operating preference, not a Helm backend gate.

---

## M14 — Multi-agent / TEAM Workflows

### Objective

Expose multi-agent execution as visible, inspectable work in Helm.

### Scope

Do not build a whole distributed scheduler yet. Start with run metadata and event visibility.

### M14a completed — TEAM Workflow Skeleton

- `POST /api/runs/{run_id}/team-workflow-template` creates a run-linked TEAM workflow.
- Template steps: planner active, executor pending, reviewer pending, verifier pending.
- Notes explicitly distinguish executor self-report from verifier verified evidence.
- Run event `team_workflow_template_initialized` records workflow id and roles.
- Verification: focused TEAM/Tutor tests plus full suite `91 passed`.

### Data model proposal

- `agent_tasks`
  - `id`, `run_id`, `role`, `status`, `goal`, `summary`, `started_at`, `finished_at`
- or encode as `run_events` first if simpler.

### UI proposal

Agent Console gets:

- subagent lanes/cards
- role labels: implementer, critic, verifier
- status: queued/running/completed/failed
- summary and evidence fields

### Acceptance criteria

- A TEAM run can show at least two child task statuses.
- Parent verification status is explicit.
- Subagent self-report is visually distinct from verified evidence.

### Verification

- Fake subagent events in tests.
- Browser smoke: render lanes/cards and parent verification event.

---

## M15 — Persistent Task/Project Memory

**Status:** M15a done on 2026-07-26. M15b/c/d deferred.

### Objective

Make Helm able to resume projects intelligently without rereading the whole chat or depending on generic memory.

### Data model proposal

- `project_decisions`
  - decisions with date, context, impact
- `project_run_summaries`
  - run_id, short summary, changes, tests, next actions
- `project_blockers`
  - blocker, status, owner, next step
- `project_next_actions`
  - project-level next action separate from daily inbox

### Acceptance criteria

- Each completed run can save a compact summary.
- Project Workspace shows decision log + next actions.
- Context packet can include recent summaries instead of raw history.
- User can ask “where did we leave Helm?” and Helm can answer from structured project memory.

### Verification

- Tests for summary creation/listing.
- Browser smoke: complete fake run → summary appears in Project Workspace.
- Regression: summaries do not overwrite raw artifacts/events.

---

## Cross-cutting rules for M10–M15

- Always snapshot before risky Helm migrations.
- Prefer TDD for backend behavior.
- Browser smoke every UI milestone.
- Keep UI low-friction: daily flow must remain simpler than project flow.
- Tutor gate/final-output behavior is removed from live Helm; do not reintroduce it into general Helm dev paths unless explicitly scoped.
- Maintain `docs/HELM_CONTEXT.md` after significant architecture changes.

## Suggested next implementation task

Start with **M14d — Real TEAM execution/spawn bridge**:
- Replace fake/test TEAM execution with real subagent spawning via delegate_task or Hermes ACP bridge.
- Keep self-report vs verified evidence distinction from M14c.
- Wire TEAM workflow steps to actual subagent lifecycle.
- Update Project Workspace / Agent Console to reflect real agent status.
- Keep M15a run summaries as the persistence layer for TEAM context resumption.

M14c fake/test TEAM execution bridge is now complete: steps can track agent goal/status/self-report/verified evidence, while verifier evidence stays separate from executor self-report.
