#!/usr/bin/env bash
# Deploy the development repo to Helm Live.
#
# Why this exists: until 2026-08-18 Live ran with WorkingDirectory set to the
# development repo, so editing a file *was* deploying -- there was no gate, and
# a half-finished edit could execute under Filip's running UI. Now Live serves a
# separate checkout and deploying is this explicit, reviewable step.
#
# Usage:
#   scripts/deploy_live.sh            # deploy committed HEAD
#   scripts/deploy_live.sh --dry-run  # show what would change, touch nothing
set -euo pipefail

DEV_REPO="${HOME}/ObsidianVault/helm/dev"
LIVE_SRC="${HOME}/ObsidianVault/helm/live"
LIVE_DB="${HOME}/ObsidianVault/helm/data/workspace.db"
BACKUP_DIR="${HOME}/ObsidianVault/helm/backups"

DRY_RUN=0
[[ "${1:-}" == "--dry-run" ]] && DRY_RUN=1

cd "$DEV_REPO"

# Only committed work is deployable: a dirty tree means the thing you would ship
# is not the thing you tested.
if [[ -n "$(git status --porcelain)" ]]; then
  echo "REFUSING: development tree is dirty. Commit or stash first:" >&2
  git status --short >&2
  exit 1
fi

# Never overwrite unreviewed edits in the production checkout.
if [[ -n "$(git -C "$LIVE_SRC" status --porcelain)" ]]; then
  echo "REFUSING: live tree is dirty. Reconcile it before deployment:" >&2
  git -C "$LIVE_SRC" status --short >&2
  exit 1
fi

dev_branch="$(git branch --show-current)"
if [[ -z "$dev_branch" ]]; then
  echo "REFUSING: development checkout is detached; deploy requires a branch." >&2
  exit 1
fi

dev_head="$(git rev-parse HEAD)"
live_head="$(git -C "$LIVE_SRC" rev-parse HEAD)"

if [[ "$dev_head" == "$live_head" ]]; then
  echo "Live is already at $(git log --oneline -1 HEAD)"
  exit 0
fi

echo "Live  : $(git -C "$LIVE_SRC" log --oneline -1)"
echo "Deploy: $(git log --oneline -1)"
echo
echo "Commits to be deployed:"
git --no-pager log --oneline "${live_head}..${dev_head}" | sed 's/^/  /'
echo
echo "Files changed:"
git --no-pager diff --stat "${live_head}..${dev_head}" | sed 's/^/  /'

if (( DRY_RUN )); then
  echo
  echo "(dry run -- nothing changed)"
  exit 0
fi

# The DB is the irreplaceable part; use SQLite's online backup API so committed WAL data is included.
mkdir -p "$BACKUP_DIR"
backup="$BACKUP_DIR/workspace.db.$(date +%Y%m%dT%H%M%S)"
python3 "$DEV_REPO/scripts/backup_sqlite_db.py" "$LIVE_DB" "$backup"
echo
echo "DB backed up: $backup"

# Dev is the local source of truth; the old origin path predates the directory migration.
git -C "$LIVE_SRC" fetch --quiet "$DEV_REPO" "$dev_branch"
git -C "$LIVE_SRC" checkout --quiet "$dev_head"
echo "Live checkout now at: $(git -C "$LIVE_SRC" log --oneline -1)"

systemctl --user restart helm-live.service
sleep 3

if ! systemctl --user is-active --quiet helm-live.service; then
  echo "FAILED: helm-live did not come back up. Recent log:" >&2
  journalctl --user -u helm-live.service -n 25 --no-pager >&2
  exit 1
fi

code="$(curl -s -m 10 -o /dev/null -w '%{http_code}' http://localhost:8790/health || true)"
if [[ "$code" != "200" ]]; then
  echo "FAILED: /health returned $code" >&2
  journalctl --user -u helm-live.service -n 25 --no-pager >&2
  exit 1
fi

echo "Deployed and healthy: http://home-server.tail2f547f.ts.net:8790/"
