# Helm task ledger

Copy this file to `~/.hermes/cache/scratch/` at task start. Keep it concise; do not put credentials, message contents, or user DB data here.

## Goal and boundary

- Goal:
- In scope:
- Non-goals / approval boundary (especially Live/deploy):
- Acceptance checks:

## Starting state — record before edits

- Started at:
- Dev repo / branch / HEAD:
- Dev pre-existing dirty paths (or `clean`):
- Live repo / branch / HEAD (read-only):
- Live pre-existing dirty paths (or `clean`):
- Snapshot path(s), if needed:

## Changes

- Files/behavior changed:
- Pre-existing changes kept separate or intentionally included:
- Commit(s):

## Verification

Set `HELM_VERIFY_LEDGER` to this file when running `scripts/verify_dev.sh` so the report links back here. Record the exact tree/commit tested; do not merge outputs from delayed processes with a different session ID.

- Focused tests: command → result → process/session ID
- Full suite: command → result → process/session ID
- Static/docs/UI checks:
- Dev HTTP/browser/DOM check (state what was and was not exercised):
- Verification report path:

## Review

- Reviewer/task ID:
- Exact HEAD or diff reviewed:
- Blockers and disposition:
- Parent verification:

## Remaining / handoff

- Open issues or blockers:
- Live dirty state / approval needed:
- Next action:
