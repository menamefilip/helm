# Helm Dev / Live split

Until 2026-08-18 there was **one** `helm-live.service`, and its `WorkingDirectory`
was `/home/filip/bob-workspace` — the development repo itself. Editing `app/main.py`
changed the code under the service Filip was actively using; "committing to prod"
only recorded what had already been live for hours. There was no staging.

## Current topology

Last verified: 2026-10-26. Live and Dev are separate checkouts. `b08441f` is the historical M27 release baseline; read the actual Live checkout `HEAD` for current parity. Later changes move from Dev to Live only through the guarded deploy script. Terminology: see [[HELM_GLOSSARY]], especially the distinction between a local commit, GitHub push, and Live deploy. For the current M28 Live-IDE goal and source-root boundary, see [[HELM_LIVE_IDE_ROADMAP]].

| | Live | Dev |
|---|---|---|
| URL | http://home-server.tail2f547f.ts.net:8790/ | http://home-server.tail2f547f.ts.net:8791/ |
| unit | `helm-live.service` | `helm-dev.service` |
| code | `/home/filip/ObsidianVault/helm/live` (separate checkout) | `/home/filip/ObsidianVault/helm/dev` (working repo) |
| UI source | `/home/filip/ObsidianVault/helm/live/shared-ui` | `/home/filip/ObsidianVault/helm/dev/shared-ui` |
| database | `/home/filip/ObsidianVault/helm/data/workspace.db` | `/home/filip/ObsidianVault/helm/dev/data/dev/workspace.db` |
| workspace root | `/home/filip/ObsidianVault/helm/workspace-live` | `/home/filip/ObsidianVault/helm/workspace-dev` |
| reload on edit | no — guarded deployment required | yes (`--reload`) |
| shared UI mirror | not served directly | `/home/filip/ObsidianVault/helm/ui` (Syncthing target) |

Code edits belong only in Dev. Live is a separate, read-only checkout; do not hand-edit it.

Editing the dev repo can no longer affect Live: different checkout, different UI
root, different DB. Verified by injecting a marker into `shared-ui/app.js` and
confirming only 8791 served it.

## Deploying

```bash
scripts/deploy_live.sh --dry-run   # show commits + files that would ship
scripts/deploy_live.sh             # deploy
```

The script refuses if either Dev or Live checkout is dirty; a dirty tree is never
silently overwritten. It reads the current committed Dev branch locally (no
GitHub push is required), fetches that commit into the Live checkout, creates a
verified, WAL-consistent backup with SQLite's online backup API at
`~/ObsidianVault/helm/backups/`, restarts the unit, then verifies `/health` is 200.
`--dry-run` is read-only. Live deployment still requires Filip's explicit approval.

## Two things that matter

**The DB is outside every git checkout.** Live uses
`~/ObsidianVault/helm/data/workspace.db`; Dev uses
`~/ObsidianVault/helm/dev/data/dev/workspace.db`. The Live DB is backed up to
`~/ObsidianVault/helm/backups/` before each approved deployment.

**UI roots are explicitly per-instance.** Live serves
`~/ObsidianVault/helm/live/shared-ui`; Dev serves
`~/ObsidianVault/helm/dev/shared-ui`. `~/ObsidianVault/helm/ui` is the shared
Syncthing mirror, not the runtime root for either service.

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
