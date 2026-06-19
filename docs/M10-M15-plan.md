# Helm M10–M15 Execution Plan

> For Bob/Hermes: load `docs/HELM_CONTEXT.md` before implementing this plan. Use Adaptive Router. For implementation milestones use SOLO+CRITIC or TEAM with tests + browser verification.

Last updated: 2026-06-18 UTC

## Goal

Turn Helm from a working AI workspace into Filip's practical personal AI operating system: goals, school tutoring, Telegram continuity, context efficiency, multi-agent work, and persistent project memory.

## Recommended order

1. **M12 — Telegram ↔ Helm Sync**
2. **M11 — Tutor AI System**
3. **M14 — Multi-agent / TEAM Workflows**
4. **M15 — Persistent Task/Project Memory**

Reasoning: M10 created the organizing spine and M13-light now provides deterministic context packets. M12 should sync real channels next; M11 plugs school into the spine; M14/M15 become more useful once goals/context/history are structured.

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

### Objective

Add school tutoring workflows without violating Filip's rule: finished school outputs only after explicit permission.

### Scope

Use Tutor AI as a guided workflow, not answer factory.

### Workflow

`classify → plan → explain → ask questions → practice → check → only then final output if explicit_permission=true`

### Existing foundation

- `app/tutor_policy.py`
- `TutorClassifyRequest`
- User profile says school outputs require explicit permission.
- M11a Tutor Gate MVP:
  - `/api/tutor/classify` returns structured gate metadata: `classification`, `allowed_actions`, `blocked_actions`, `requires_explicit_permission`, `reply_sk`, `next_prompt_sk`.
  - LEARN UI calls the tutor gate before `/api/chats/{chat_id}/run-loop`.
  - Blocked finished schoolwork does not create a run and shows Tutor AI boundary.
- M11b Tutor Workflow Backend:
  - Backend blocks finished schoolwork at run-creation boundary, including direct API bypass attempts from non-learning chats.
  - `RunCreate` and `ChatRunCreate` include `explicit_permission` for allowed final-output runs.
  - Safe learning runs inject Tutor workflow steps into `input.md`, Tutor guardrails into `run-contract.md`, and record `tutor_workflow_initialized`.
  - Classifier covers common Slovak school-output terms such as `esej`, `seminárna`, `projekt`, `domáca`, `maturita`.
  - Verification: `89 passed`, JS syntax OK, browser/API smoke safe run + blocked essay 409 + 0 console errors.

### Acceptance criteria

- Tutor mode/classifier detects school-like requests.
- UI clearly marks Tutor AI boundary.
- Without explicit permission, Bob scaffolds/explains/asks; does not produce final school deliverable.
- With explicit permission, final output can be generated.
- Tutor tasks can link to goals/daily plan.

### Verification

- Tests for allowed/disallowed outputs.
- Browser smoke in `learning` mode.
- Regression: non-school Helm dev task is not blocked by tutor policy.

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
- Do not mix school Tutor final-output behavior with general Helm dev behavior.
- Maintain `docs/HELM_CONTEXT.md` after significant architecture changes.

## Suggested next implementation task

Start with **M12 — Telegram ↔ Helm Sync MVP**:

1. Define M12a minimum: Helm run report delivery / explicit Telegram quick capture path.
2. Keep external Telegram sends behind explicit user request/permission.
3. Add local tests for report/capture data shaping before any real send.
4. Verify no accidental cross-topic/thread delivery.

Stop before building full two-way message mirroring unless explicitly scoped.
