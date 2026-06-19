# M13-light Context Engine Brief

Last updated: 2026-06-07 UTC  
Prepared by: M10.9 post-M10 context/index reset  
Status: Implemented as M13-light API MVP on 2026-06-07; kept as acceptance/reference doc

## Objective

Build the minimum deterministic context engine for Helm: a compact, inspectable context packet for a chat/run so Bob can use relevant project context, goals, daily focus, recent conversation, run status, safety state, and pinned files without rereading the whole app/history.

This is **M13-light**, not full memory/vector search.

## Why now

M10 created the organizing spine:

- visions/life direction,
- project goals with hierarchy/horizon,
- daily focus and daily plan items,
- everyday items linked to goals.

M13-light should use that spine to make future Bob runs cheaper, faster, and more consistent.

## Proposed API

Add:

- `GET /api/chats/{chat_id}/context-packet`

Optional query params, if useful but not mandatory:

- `max_chars`: default compact cap, e.g. `12000`; hard max e.g. `20000`.
- `include_recent_messages`: default true.
- `include_runs`: default true.

Return JSON:

```json
{
  "chat_id": 1,
  "project_id": 1,
  "generated_at": "...",
  "char_count": 1234,
  "max_chars": 12000,
  "sections": [
    {"key": "identity", "title": "Identity", "content": "..."},
    {"key": "project", "title": "Project", "content": "..."},
    {"key": "goals", "title": "Active goals", "content": "..."},
    {"key": "daily", "title": "Today", "content": "..."},
    {"key": "recent_messages", "title": "Recent messages", "content": "..."},
    {"key": "runs", "title": "Recent runs", "content": "..."},
    {"key": "safety", "title": "Safety", "content": "..."},
    {"key": "files", "title": "Pinned files", "content": "..."}
  ],
  "packet_markdown": "# Helm Context Packet\n..."
}
```

## Data sources

Use existing deterministic data only.

### Identity / project

From:

- `chats`
- `projects`
- project `CONTEXT.md` through project workspace helpers/API behavior.

Include:

- project name/mode/root path,
- chat title/mode,
- concise project context excerpt.

### Goals

From:

- `goal_visions`
- `project_goals`
- `everyday_items.goal_id`
- `daily_plan_items.goal_id`

Include:

- active vision(s), if linked,
- active outcome/quarter/month/week goals for the project,
- parent/child relation in plain text,
- today's goal-linked items.

Do not include huge descriptions unbounded.

### Daily focus

From:

- `daily_plans`
- `daily_plan_items`
- `everyday_items` in `today` bucket

Include:

- today's focus,
- open daily plan items,
- relevant Today bucket items,
- waiting items only if short and relevant.

Use local server date for today unless endpoint accepts date param later.

### Recent messages

From:

- `messages`

Include:

- last N user/assistant messages with truncation,
- no raw huge artifacts,
- preserve roles and timestamps if available.

Start with N=8 or compact char cap.

### Recent runs

From:

- `runs`
- `run_events`

Include:

- latest 3–5 runs for chat/project,
- status/current stage/stage status,
- final error if any,
- latest important event types,
- artifact path only, not full artifact contents.

Do not add persistent run summaries in M13-light unless explicitly scoped. That belongs to M15 or a later summary table.

### Safety / policy

From:

- `app_settings` for live Safety ON/OFF state.
- A small explicit packet policy note for Filip's known rule: ask before external action. Do not make backend depend on opaque assistant system memory.

Include:

- Safety ON/OFF state,
- reminder: ask before external action,
- runtime approval state if latest run has pending approval.

### Pinned files

From:

- `project_files`

Include:

- pinned path/label/kind,
- do not read arbitrary file contents in M13-light by default.

## Non-goals

Do not build in M13-light:

- vector database,
- semantic search,
- embeddings,
- automatic long-term memory writing,
- AI-generated summaries stored permanently,
- full Telegram sync,
- major UI redesign,
- file-content ingestion beyond short project context/pinned metadata.

## Backend implementation approach

1. Add tests first in `tests/test_api.py`.
2. Implement helper functions in `app/main.py` or small helper module if extraction is clearly cleaner.
3. Add route `GET /api/chats/{chat_id}/context-packet`.
4. Reuse existing validators/helpers where possible.
5. Keep packet building deterministic and capped.

Potential helper functions:

- `_truncate(text, limit)`
- `_section(key, title, content)`
- `_build_context_packet(conn, chat_id, max_chars)`
- `_recent_messages_context(conn, chat_id, limit)`
- `_goals_context(conn, project_id)`
- `_daily_context(conn, today)`
- `_recent_runs_context(conn, chat_id)`

## Acceptance criteria

Backend/API:

- `GET /api/chats/{chat_id}/context-packet` returns 200 for valid chat.
- Invalid chat returns 404.
- Packet includes sections: identity/project, goals, daily focus, recent messages, recent runs, safety, pinned files.
- Packet has deterministic ordering.
- Packet respects max char cap and exposes `char_count`.
- Packet does not include raw artifact contents.
- Packet works when there are no goals/runs/daily plan yet.
- Packet includes M10 goal/daily data when present.

Tests:

- no-data/minimal chat packet.
- packet with active goal hierarchy and daily focus.
- packet with recent messages and a run.
- max length/truncation behavior.
- no raw artifact inclusion.
- invalid chat 404.

UI:

- M13-light does not require full UI.
- Optional small debug view later can show packet size/sections near context meter.
- Existing context meter should remain compatible; it can still use current endpoint until M13-light is wired in.

## Verification commands

From `/home/filip/bob-workspace`:

```bash
pytest -q tests/test_api.py::test_context_packet_minimal_chat
pytest -q
```

If UI is touched:

```bash
python - <<'PY'
from pathlib import Path
import re, subprocess, tempfile
html=Path('/home/filip/ObsidianVault/Bob-File-Share/index.html').read_text()
scripts=re.findall(r'<script>(.*?)</script>', html, flags=re.S)
with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False) as f:
    f.write('\n'.join(scripts))
    path=f.name
print(path)
subprocess.run(['node','--check',path], check=True)
PY
```

Browser/API smoke:

- start uvicorn on `127.0.0.1:8765`,
- hit `/health`,
- call `/api/chats/{chat_id}/context-packet`,
- verify sections and `char_count`,
- if UI touched, verify context display through browser DOM.

## Risks / critic checklist

- Packet too large: enforce truncation and char budget.
- Packet too vague: include exact goal/focus/run metadata.
- Packet leaks too much: avoid raw artifacts and arbitrary file reads.
- Packet stale: generated on request from DB/files, not cached in M13-light.
- Confuses daily vs project scope: Everyday items stay lightweight; Project Workspace goals remain project-scoped.
- Future M15 conflict: do not add persistent memory tables prematurely.

## Expected next step

Implement M13-light with SOLO+CRITIC or TEAM:

1. Write tests for context packet.
2. Implement deterministic packet builder.
3. Verify full suite.
4. Critic review for leakage/staleness/over-scope.
5. Browser/API smoke.
6. After completion, run the milestone context/index reset again.
