# Helm Dev / Live split

Until 2026-08-18 there was **one** `helm-live.service`, and its `WorkingDirectory`
was `/home/filip/bob-workspace` — the development repo itself. Editing `app/main.py`
changed the code under the service Filip was actively using; "committing to prod"
only recorded what had already been live for hours. There was no staging.

## Current topology

| | Live | Dev |
|---|---|---|
| URL | http://home-server.tail2f547f.ts.net:8790/ | http://home-server.tail2f547f.ts.net:8791/ |
| unit | `helm-live.service` | `helm-dev.service` |
| code | `/home/filip/helm-live-src` (separate checkout) | `/home/filip/bob-workspace` (working repo) |
| UI files | `/home/filip/helm-live-src/shared-ui` | `/home/filip/bob-workspace/shared-ui` |
| database | `/home/filip/helm-live-data/workspace.db` | `<repo>/data/dev/workspace.db` |
| workspace root | `/home/filip/helm-live` | `/home/filip/helm-dev` |
| reload on edit | no — deploy required | yes (`--reload`) |
| badge in UI | none | gold **HELM-DEV** next to the logo |

Editing the dev repo can no longer affect Live: different checkout, different UI
root, different DB. Verified by injecting a marker into `shared-ui/app.js` and
confirming only 8791 served it.

## Deploying

```bash
scripts/deploy_live.sh --dry-run   # show commits + files that would ship
scripts/deploy_live.sh             # deploy
```

The script refuses to run on a dirty tree (what you'd ship wouldn't be what you
tested), backs up the live DB to `~/helm-backups/` first, checks out the dev
repo's `HEAD` in the live checkout, restarts the unit, then verifies `/health`
returned 200 — and dumps the journal if it didn't.

## Two things that matter

**The DB is outside every git checkout.** `data/` is gitignored, so while the
live DB lived at `<repo>/data/live/workspace.db` a `git clean -xfd` would have
silently deleted real chat history. Code is recoverable from git; the DB is not.
It is backed up to `~/helm-backups/` before every deploy.

**`HELM_SHARED_UI_ROOT` is why the split works for UI work.** `SHARED_UI_ROOT`
used to be hardcoded to the Obsidian mirror, so both instances served the *same*
`app.js` no matter which checkout they ran from — the split would have looked
correct for backend changes while not existing at all for frontend changes.

## Verification

```bash
systemctl --user is-active helm-live.service helm-dev.service
curl -s localhost:8790/health    # {"status":"ok",...}            <- no env => live
curl -s localhost:8791/health    # {"status":"ok",...,"env":"dev"}
pytest tests/test_dev_prod_split.py -q
```

`tests/test_dev_prod_split.py` pins the configuration itself: Live must not run
from the dev repo, the live DB must sit outside any checkout, the two instances
must not share DB/root/UI/port, and the deploy script must keep its safety gates.
