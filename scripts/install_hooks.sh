#!/usr/bin/env bash
# Install repo git hooks. Idempotent -- safe to re-run.
#
# Uses core.hooksPath so the hooks are version-controlled rather than living
# only in .git/hooks (which is not cloned and silently disappears for anyone
# else, including a fresh checkout of this repo on the server).
set -euo pipefail

repo_root="$(git rev-parse --show-toplevel)"
cd "$repo_root"

chmod +x scripts/hooks/*
git config core.hooksPath scripts/hooks

echo "hooks installed: core.hooksPath=$(git config core.hooksPath)"
echo "active hooks:"
ls -1 scripts/hooks
