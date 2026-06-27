# HELM_SYSTEM_MAP

Generated: 2026-06-20 14:51:54
Project: HELM
Root: `/home/filip/bob-workspace`

## First-Stop Files

- `HELM_CONTEXT.md` — compact project state, preserved current milestone/routing notes, and safety rules.
- `FILE_INDEX.md` — owner files, symbols, large-file warnings.
- `API_INDEX.md` — backend routes, frontend calls, DB/table hints.
- `UI_INDEX.md` — shared-ui owner map, DOM selectors, browser smoke targets.
- `TOKEN_USAGE_OPTIMIZATION.md` — chunking rules for source inspection.

## Agent Workflow

1. Read this system map.
2. Read `HELM_CONTEXT.md` — includes preserved current milestone/routing notes when present.
3. Use `FILE_INDEX.md` / `API_INDEX.md` / `UI_INDEX.md` to identify exact owner files.
4. Use injected `## Retrieved relevant chunks` as starting evidence when present; still read bounded source ranges before editing.
5. Change code/tests/docs together.
6. Run targeted verification before reporting success.

## Safe Read Policy

Never read whole by default:
- `app/main.py` — 101532 bytes
- `shared-ui/app.js` — 84077 bytes
- `tests/test_api.py` — 92554 bytes

## Suggested Tool Profile

- Normal research/chat: compact read/search toolset.
- Code edits: file + terminal + patch + tests.
- UI work: code edit profile plus browser smoke/console checks.

## Runtime Context Retrieval

- Runtime input is map-first: context navigation maps are rendered before retrieved chunks.
- `app/workspace.py` owns `HYBRID_RETRIEVAL_PATHS`, `load_retrieved_context_chunks()`, and `render_retrieved_context()`.
- `app/main.py` passes prompt/root into retrieval during run creation and emits `retrieved_context_chunk` events with path/source/line/score metadata.
- Retrieval is deterministic keyword/symbol/heading scoring; no embedding model, vector DB, or extra server process.
- Live roots `/home/filip/helm` and `/home/filip/helm-live` may fall back to `/home/filip/bob-workspace` source/docs; temp test workspaces do not.

## TEAM Workflow UI

- Backend owner: `app/main.py` TEAM endpoints around `/api/projects/{project_id}/team-workflows`, `/api/runs/{run_id}/team-workflow-template`, and `/api/team-workflows/{workflow_id}/steps/{step_id}`.
- UI owner: `shared-ui/app.js` `renderTeamWorkflowPanel()`, `renderTeamStep()`, `createTeamWorkflowTemplate()`, `updateTeamStepStatus()`.
- DOM owner: `shared-ui/index.html` `data-team-workflow-panel` and `data-team-workflow-body` inside Agent Console.
- Style owner: `shared-ui/styles.css` `.team-workflow-*` and `.team-step*` rules.
- Invariant: reviewer/verifier boundary remains visible; subagent self-report is not verified evidence.

## Regeneration

```bash
python3 /home/filip/.hermes/scripts/codebase_index_profile.py --root /home/filip/bob-workspace --project-name 'HELM' --docs-dir /home/filip/bob-workspace/docs --prefix HELM
```
