# HELM_SYSTEM_MAP

Generated: 2026-06-27 20:11:58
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
5. For M14 TEAM changes, preserve self-report vs verified-evidence separation and fake/test bridge state unless explicitly implementing M14d real spawn.
6. Change code/tests/docs together.
7. Run targeted verification before reporting success.

## Safe Read Policy

Never read whole by default:
- `app/main.py` — 105828 bytes
- `shared-ui/app.js` — 89728 bytes
- `tests/test_api.py` — 98078 bytes

## Suggested Tool Profile

- Normal research/chat: compact read/search toolset.
- Code edits: file + terminal + patch + tests.
- UI work: code edit profile plus browser smoke/console checks.

## Runtime/Context Notes

- Runtime input should include context navigation maps first, then deterministic retrieved chunks, then workflow governance/contracts, then the prompt.
- Hybrid retrieval is deterministic keyword/symbol/heading scoring with bounded chunks; no embeddings/vector DB by default.
- TEAM workflow UI owner is `shared-ui/app.js`; backend owner is `app/main.py`; schema owner is `app/db.py` + `app/schemas.py`.
- M14c bridge fields are `agent_goal`, `agent_status`, `self_report`, `verified_evidence`; real spawning is deferred to M14d.

## Regeneration

```bash
python3 /home/filip/.hermes/scripts/codebase_index_profile.py \
  --root /home/filip/bob-workspace \
  --project-name HELM \
  --docs-dir /home/filip/bob-workspace/docs \
  --prefix HELM \
  --extra-path /home/filip/ObsidianVault/Bob-File-Share/index.html \
  --extra-path /home/filip/ObsidianVault/Bob-File-Share/helm-roadmap.md \
  --extra-path /home/filip/ObsidianVault/Bob-File-Share/helm-roadmap.html
```

After regeneration, re-open `HELM_CONTEXT.md`, `HELM_SYSTEM_MAP.md`, `API_INDEX.md`, `FILE_INDEX.md`, and `UI_INDEX.md`; restore hand-maintained routing/runtime notes that static extraction cannot infer.
