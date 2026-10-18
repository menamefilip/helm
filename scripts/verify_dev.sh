#!/usr/bin/env bash
# Safe, repeatable verification entrypoint for the Helm Dev checkout.
# Read-only with respect to the repo, UI mirror, Live checkout and user databases.
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "$SCRIPT_DIR/.." && pwd)"
LIVE_DIR="${HELM_VERIFY_LIVE_DIR:-${HOME}/ObsidianVault/helm/live}"
SCRATCH_ROOT="${HELM_VERIFY_SCRATCH_ROOT:-${HOME}/.hermes/cache/scratch}"
DEV_URL="http://127.0.0.1:8791"
TASK_LEDGER="${HELM_VERIFY_LEDGER:-}"
MODE="full"
HTTP_SMOKE=0

usage() {
  cat <<'USAGE'
Usage: scripts/verify_dev.sh [--preflight-only] [--http-smoke]

Default: run read-only source/docs/UI checks and the full pytest suite with
isolated DB, workspace, and pytest temporary paths under Hermes scratch.

Options:
  --preflight-only  Write a compact state report, but run no checks/tests.
  --http-smoke      Also GET Dev /health, /, /app.js and logo; fixed to 127.0.0.1:8791.
  -h, --help        Show this help.

Set HELM_VERIFY_LEDGER=/path/to/task-ledger.md to link the report to the current task ledger.
The script never runs doc --apply, git add/commit, deploy, or DB backup.
Reports and scratch test data are retained under the scratch run directory.
USAGE
}

while (($#)); do
  case "$1" in
    --preflight-only) MODE="preflight-only" ;;
    --http-smoke) HTTP_SMOKE=1 ;;
    -h|--help) usage; exit 0 ;;
    *) printf 'Unknown option: %s\n' "$1" >&2; usage >&2; exit 2 ;;
  esac
  shift
done

if ! git -C "$REPO_ROOT" rev-parse --show-toplevel >/dev/null 2>&1; then
  printf 'Not a git checkout: %s\n' "$REPO_ROOT" >&2
  exit 2
fi

mkdir -p -- "$SCRATCH_ROOT"
RUN_DIR="$(mktemp -d "${SCRATCH_ROOT%/}/helm-verify.XXXXXXXX")"
REPORT="$RUN_DIR/REPORT.md"
FAILURES=0

record() {
  printf '%s\n' "$*" | tee -a "$REPORT"
}

run_check() {
  local label="$1"
  shift
  printf '\n### %s\n' "$label" | tee -a "$REPORT"
  if "$@" 2>&1 | tee -a "$REPORT"; then
    record "Result: PASS — $label"
  else
    local result=$?
    FAILURES=$((FAILURES + 1))
    record "Result: FAIL (exit $result) — $label"
  fi
}

record "# Helm Dev verification"
record "Generated: $(date -Is)"
record "Mode: $MODE"
record "Repository: $REPO_ROOT"
if [[ -n "$TASK_LEDGER" ]]; then
  if [[ -f "$TASK_LEDGER" ]]; then
    record "Task ledger: $TASK_LEDGER"
  else
    record "Task ledger: missing ($TASK_LEDGER)"
  fi
else
  record "Task ledger: not linked (set HELM_VERIFY_LEDGER)"
fi
DEV_BRANCH="$(git -C "$REPO_ROOT" branch --show-current || true)"
[[ -n "$DEV_BRANCH" ]] || DEV_BRANCH="(detached)"
record "Dev branch: $DEV_BRANCH"
record "Dev HEAD: $(git -C "$REPO_ROOT" rev-parse HEAD)"
DEV_STATUS="$(git -C "$REPO_ROOT" status --short)"
if [[ -n "$DEV_STATUS" ]]; then
  record "Dev worktree: dirty"
  record '```text'
  record "$DEV_STATUS"
  record '```'
else
  record "Dev worktree: clean"
fi

if git -C "$LIVE_DIR" rev-parse --show-toplevel >/dev/null 2>&1; then
  record "Live checkout: $LIVE_DIR"
  LIVE_BRANCH="$(git -C "$LIVE_DIR" branch --show-current || true)"
  [[ -n "$LIVE_BRANCH" ]] || LIVE_BRANCH="(detached)"
  record "Live branch: $LIVE_BRANCH"
  record "Live HEAD: $(git -C "$LIVE_DIR" rev-parse HEAD)"
  LIVE_STATUS="$(git -C "$LIVE_DIR" status --short)"
  if [[ -n "$LIVE_STATUS" ]]; then
    record "Live worktree: dirty (deployment remains blocked)"
    record '```text'
    record "$LIVE_STATUS"
    record '```'
  else
    record "Live worktree: clean"
  fi
else
  LIVE_STATUS="unavailable"
  record "Live checkout: unavailable (read-only status check skipped)"
fi

if [[ -z "$DEV_STATUS" && -n "$(git -C "$REPO_ROOT" branch --show-current)" && -z "$LIVE_STATUS" ]]; then
  record "Deployment gate: worktrees clean; explicit approval and deploy script still required"
else
  record "Deployment gate: blocked/not ready; this script will not deploy"
fi

if [[ "$MODE" == "preflight-only" ]]; then
  record "Tests: skipped (--preflight-only)"
  record "Verification: PREFLIGHT ONLY"
  record "Report: $REPORT"
  exit 0
fi

cd "$REPO_ROOT"
run_check "Docs freshness (default dry-run)" python3 scripts/helm_doc_refresh.py
run_check "CODE_INDEX freshness" python3 scripts/generate_code_index.py --check
run_check "Shared UI source/mirror equality" python3 scripts/sync_shared_ui.py --check
run_check "Deploy script syntax" bash -n scripts/deploy_live.sh
run_check "Pre-commit hook syntax" bash -n scripts/hooks/pre-commit
run_check "Shared UI JavaScript syntax" node --check shared-ui/app.js
run_check "Diff whitespace" git diff --check HEAD

if (( HTTP_SMOKE )); then
  run_http_smoke() {
    python3 - "$DEV_URL" <<'PY'
import json
import sys
import urllib.request

base = sys.argv[1].rstrip("/")
checks = ("/health", "/", "/app.js", "/assets/helm-logo.png")
for path in checks:
    with urllib.request.urlopen(base + path, timeout=8) as response:
        payload = response.read()
        content_type = response.headers.get_content_type()
        if response.status != 200:
            raise SystemExit(f"{path}: HTTP {response.status}")
        if path == "/health":
            health = json.loads(payload)
            if health.get("status") != "ok" or health.get("env") != "dev":
                raise SystemExit(f"/health did not identify a healthy Dev service: {health!r}")
        if path == "/assets/helm-logo.png" and content_type != "image/png":
            raise SystemExit(f"logo returned unexpected content type: {content_type}")
        print(f"{path}: HTTP {response.status}, {content_type}, {len(payload)} bytes")
PY
  }
  run_check "Dev HTTP smoke (read-only GETs)" run_http_smoke
else
  record "HTTP smoke: skipped (pass --http-smoke to opt in)"
fi

run_tests() {
  mkdir -p "$RUN_DIR/db" "$RUN_DIR/workspace" "$RUN_DIR/tmp" "$RUN_DIR/pytest"
  env -u PYTEST_ADDOPTS \
    BOB_WORKSPACE_DB="$RUN_DIR/db/workspace.db" \
    HELM_WORKSPACE_ROOT="$RUN_DIR/workspace" \
    HELM_SHARED_UI_ROOT="$REPO_ROOT/shared-ui" \
    TMPDIR="$RUN_DIR/tmp" \
    pytest -q --basetemp "$RUN_DIR/pytest"
}
run_check "Full pytest suite (isolated scratch DB/workspace)" run_tests

if (( FAILURES )); then
  printf '\nVerification: FAIL (%s check(s) failed)\n' "$FAILURES" | tee -a "$REPORT"
  record "Report: $REPORT"
  exit 1
fi
printf '\nVerification: PASS\n' | tee -a "$REPORT"
record "Report: $REPORT"
