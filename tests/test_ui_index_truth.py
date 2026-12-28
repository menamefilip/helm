"""UI_INDEX.md must not lie to the runtime agent.

It is served straight into the run's input.md as the "first-stop map" of
the browser UI. When it pointed at the generated app.js bundle and at 6
functions deleted in M26, the field run (2026-12-28) spent 26
list-directory calls hunting for owners that did not exist.

Rule: every backticked plain-identifier symbol in the "Where to edit" /
module-map sections must resolve to a real definition in
shared-ui/ui/*.js (or be a known CLI tool name).
"""
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
INDEX = REPO / "docs" / "UI_INDEX.md"
UI_DIR = REPO / "shared-ui" / "ui"

# a backticked token that is a plain identifier = candidate function reference
FUNCTION_CALLS = re.compile(r"`([a-z][A-Za-z0-9_]{4,})`")
MARKUP_BACKEND = ("function {name}", "{name} =", "const {name} =", "let {name} =")
# CLI tools / this test's own name — not UI functions
NON_FUNCTION_TOKENS = {"read_file", "search_files", "test_ui_index_truth"}
# lines legitimately mentioning app.js (build/check commands, generator notes)
ALLOWED_APP_JS_LINES = ("build_app_js", "node --check", "python3", "GENERATED", "generated", "Never open", "Never edit")


def _ui_sources() -> str:
    return "\n".join(p.read_text(encoding="utf-8") for p in sorted(UI_DIR.glob("*.js")))


def test_ui_index_exists():
    assert INDEX.is_file()


def test_ui_index_function_symbols_exist():
    text = INDEX.read_text(encoding="utf-8")
    names = [n for n in FUNCTION_CALLS.findall(text) if n not in NON_FUNCTION_TOKENS]
    assert names, "expected at least one `symbol` reference in UI_INDEX"
    src = _ui_sources()
    missing = [
        n
        for n in sorted(set(names))
        if not any(pat.format(name=n) in src for pat in MARKUP_BACKEND)
    ]
    assert not missing, f"UI_INDEX references functions that do not exist in ui/*.js: {missing}"


def test_ui_index_does_not_point_at_generated_bundle():
    """The GENERATED app.js must never be listed as an edit target."""
    text = INDEX.read_text(encoding="utf-8")
    for line in text.splitlines():
        if "app.js" in line and not any(allowed in line for allowed in ALLOWED_APP_JS_LINES):
            raise AssertionError(f"UI_INDEX lists shared-ui/app.js without marking it generated: {line!r}")


def test_ui_index_module_map_covers_every_ui_file():
    """Every shared-ui/ui/*.js module appears in the module map."""
    text = INDEX.read_text(encoding="utf-8")
    missing = sorted(p.name for p in UI_DIR.glob("*.js") if f"`{p.name}`" not in text)
    assert not missing, f"UI_INDEX module map missing: {missing}"
