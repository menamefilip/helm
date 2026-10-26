# HELM_SYSTEM_MAP

Generated: 2026-10-26 19:42:50
Project: HELM
Root: `/home/filip/ObsidianVault/helm/dev`

## First-Stop Files

- `HELM_CONTEXT.md` — compact project state and safety rules.
- `FILE_INDEX.md` — owner files, symbols, large-file warnings.
- `API_INDEX.md` — backend routes, frontend calls, DB/table hints.

## Agent Workflow

1. Read this system map.
2. Read `HELM_CONTEXT.md` — includes preserved current milestone/routing notes when present.
3. Use `FILE_INDEX.md` / `API_INDEX.md` to identify exact owner files.
4. Read bounded chunks from owner files.
5. Change code/tests/docs together.
6. Run targeted verification before reporting success.

## Safe Read Policy

Never read whole by default:
- `app/main.py` — 164090 bytes
- `shared-ui/app.js` — 105101 bytes
- `tests/test_api.py` — 139806 bytes

## Suggested Tool Profile

- Normal research/chat: compact read/search toolset.
- Code edits: file + terminal + patch + tests.
- UI work: code edit profile plus browser smoke/console checks.

## Regeneration

```bash
python3 /home/filip/.hermes/scripts/codebase_index_profile.py --root /home/filip/ObsidianVault/helm/dev --project-name 'HELM' --docs-dir /home/filip/ObsidianVault/helm/dev/docs --prefix HELM
```
