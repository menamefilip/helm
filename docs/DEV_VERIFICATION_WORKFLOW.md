# Helm Dev verification workflow

Use this for multi-file Helm work. It is a Dev verification procedure, **not** deployment approval.

## 1. Start with a compact task ledger

Copy `docs/HELM_TASK_LEDGER_TEMPLATE.md` to Hermes scratch before editing. Record the Dev branch/HEAD, pre-existing dirty paths, Live branch/HEAD/status (read-only), scope, acceptance checks, and any approval boundary. Keep the ledger short; store large logs and the verification report in scratch and link to them.

When unrelated pre-existing changes are present, separate them from the milestone commit when safe. Preserve them; do not reset, amend, or rewrite history merely to make the diff look clean.

## 2. Iterate cheaply

- Write a focused failing regression test for each behavior change, then run that test while iterating.
- Use scratch DB/workspace paths. Never let pytest inherit the app's default database paths.
- Do not run the entire suite after every small fix. Run it once after implementation and review are frozen.
- If a test-only change follows that full run, run the new test and report it separately; do not claim the earlier full run covered it.

## 3. Refresh documentation once per batch

- Snapshot before manual docs/index edits or `--apply`.
- Apply generated docs/mirrors once after the batch, then run the default read-only `python3 scripts/helm_doc_refresh.py` and index/UI `--check` commands.
- Never use `--apply` against real docs or mirrors from tests.

## 4. Review one frozen candidate

- Freeze code before requesting review and include the exact HEAD/commit (or a stable diff hash) and review scope.
- Use one final reviewer for the candidate; cancel superseded reviews. Treat delayed results as stale until their session and reviewed HEAD match.
- Parent verifies each blocker against the current files/tests and updates the ledger.

## 5. Final Dev verification

From any directory, run:

```bash
scripts/verify_dev.sh
```

This runs read-only docs/index/UI/syntax/diff checks and the full pytest suite with a scratch DB, workspace, and pytest temp directory. It writes a compact report and logs under `~/.hermes/cache/scratch/helm-verify.*`.

Optional checks:

```bash
HELM_VERIFY_LEDGER="$HOME/.hermes/cache/scratch/helm-task-ledgers/task.md" scripts/verify_dev.sh --http-smoke
scripts/verify_dev.sh --preflight-only
```

`HELM_VERIFY_LEDGER` adds a link to the task ledger in the report. `--http-smoke` is hard-pinned to `http://127.0.0.1:8791`, makes GET-only requests, and refuses HTTP redirects; it cannot be redirected to Live. The script never applies docs, stages/commits files, backs up a real database, restarts services, or deploys. UI behavior changes still need a manual browser/DOM check; HTTP smoke is not a substitute.

## 6. Commit and release boundary

- Review the staged diff, including pre-existing changes, generated docs, and binary assets.
- Commit verified Dev work locally; confirm Dev status and tracked assets after commit.
- Run the guarded deploy dry-run only as a read-only gate. Dirty Dev or Live must block it. Live deployment remains a separate action requiring explicit approval; this workflow never deploys.
