# HELM_SYSTEM_MAP

Generated: 2026-06-18 17:32:08
Project: HELM
Root: `/home/filip/bob-workspace`

## First-Stop Files

- `HELM_CONTEXT.md` — compact project state and safety rules.
- `FILE_INDEX.md` — owner files, symbols, large-file warnings.
- `API_INDEX.md` — backend routes, frontend calls, DB/table hints.
- `UI_INDEX.md` — shared UI symbols/DOM/browser-smoke map.
- `TOKEN_USAGE_OPTIMIZATION.md` — chunked-read and low-token workflow rules.

## Runtime Context Retrieval

- `input.md` includes the map stack first, then `## Retrieved relevant chunks` from a local hybrid retriever.
- Retriever sources are allowlisted Helm source/docs paths (`app/`, `shared-ui/`, `tests/test_api.py`, and core docs).
- Selection is deterministic keyword/symbol/heading scoring, not embeddings/vector DB; use it as a cheap starting layer and verify exact lines before edits.

## Agent Workflow

1. Read this system map.
2. Read `HELM_CONTEXT.md` — includes preserved current milestone/routing notes when present.
3. Use `FILE_INDEX.md` / `API_INDEX.md` to identify exact owner files.
4. Read bounded chunks from owner files.
5. Change code/tests/docs together.
6. Run targeted verification before reporting success.

## Safe Read Policy

Never read whole by default:
- `app/main.py` — 111035 bytes
- `/home/filip/ObsidianVault/Bob-File-Share/index.html` — 153126 bytes
- `tests/test_api.py` — 91523 bytes

## Suggested Tool Profile

- Normal research/chat: compact read/search toolset.
- Code edits: file + terminal + patch + tests.
- UI work: code edit profile plus browser smoke/console checks.

## Regeneration

```bash
python3 /home/filip/.hermes/scripts/codebase_index_profile.py --root /home/filip/bob-workspace --project-name 'HELM' --docs-dir /home/filip/bob-workspace/docs --prefix HELM
```
