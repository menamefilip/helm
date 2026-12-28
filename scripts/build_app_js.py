#!/usr/bin/env python3
"""Rebuild shared-ui/app.js by concatenating shared-ui/ui/*.js in order.

`ui/*.js` are the sources of truth for the shared UI; `shared-ui/app.js` is a
generated artifact kept byte-identical to the concatenation so that the
linear js.index() slicing tests, the symbol index, and the /app.js endpoint
keep working unchanged.

  build_app_js.py          regenerate app.js
  build_app_js.py --check  fail (exit 1) if app.js is stale, write nothing

UI_MODULE_ORDER must list every ui/*.js exactly once; a new module added
without an order entry fails loudly rather than silently dropping out.
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
UI_DIR = REPO_ROOT / "shared-ui" / "ui"
TARGET = REPO_ROOT / "shared-ui" / "app.js"

UI_MODULE_ORDER = [
    "state",
    "projects",
    "everyday",
    "workspace",
    "chat",
    "console",
    "events",
    "composer",
    "view",
    "tree",
    "fileviewer",
    "settings",
    "boot",
]


def concatenated_text() -> str:
    on_disk = {p.stem for p in UI_DIR.glob("*.js")}
    missing_order = sorted(on_disk - set(UI_MODULE_ORDER))
    missing_files = sorted(set(UI_MODULE_ORDER) - on_disk)
    if missing_order or missing_files:
        raise SystemExit(
            "UI module order out of sync with shared-ui/ui/: "
            f"unordered={missing_order} missing={missing_files}"
        )
    return "".join((UI_DIR / f"{name}.js").read_text(encoding="utf-8") for name in UI_MODULE_ORDER)


def main() -> None:
    check_only = "--check" in sys.argv[1:]
    fresh = concatenated_text()
    current = TARGET.read_text(encoding="utf-8") if TARGET.exists() else None
    if current == fresh:
        print(f"OK: {TARGET} matches ui/*.js concatenation")
        return
    if check_only:
        raise SystemExit(f"STALE: {TARGET} does not match ui/*.js concatenation; run scripts/build_app_js.py")
    TARGET.write_text(fresh, encoding="utf-8")
    print(f"Wrote {TARGET} ({len(fresh)} bytes) from {len(UI_MODULE_ORDER)} ui modules")


if __name__ == "__main__":
    main()
