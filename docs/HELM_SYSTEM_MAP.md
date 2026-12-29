# HELM_SYSTEM_MAP

Generated: 2026-12-29 11:03:26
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
- `shared-ui/app.js` — 148748 bytes
- `shared-ui/styles.css` — 87679 bytes
- `shared-ui/vendor/monaco/base/worker/workerMain.js` — 376515 bytes
- `shared-ui/vendor/monaco/editor/editor.main.css` — 131858 bytes
- `shared-ui/vendor/monaco/editor/editor.main.js` — 3766654 bytes

## Suggested Tool Profile

- Normal research/chat: compact read/search toolset.
- Code edits: file + terminal + patch + tests.
- UI work: code edit profile plus browser smoke/console checks.

## Regeneration

```bash
python3 /home/filip/.hermes/scripts/codebase_index_profile.py --root /home/filip/ObsidianVault/helm/dev --project-name 'HELM' --docs-dir /home/filip/ObsidianVault/helm/dev/docs --prefix HELM
```
