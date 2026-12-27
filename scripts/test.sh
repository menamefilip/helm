#!/usr/bin/env bash
set -euo pipefail
pytest -q
python3 scripts/build_app_js.py --check
node --check shared-ui/app.js
for f in shared-ui/ui/*.js; do node --check "$f"; done
