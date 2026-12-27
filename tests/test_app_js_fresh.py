"""shared-ui/app.js must stay the exact concatenation of shared-ui/ui/*.js.

The ui/*.js modules are the source of truth; app.js is the generated artifact
that the serving endpoint, symbol index and linear-slicing tests consume.
Editing ui/*.js without regenerating app.js would ship stale UI code while
every other test kept passing, so freshness is asserted here.
"""
from pathlib import Path

from scripts.build_app_js import TARGET, concatenated_text


def test_generated_app_js_matches_ui_sources():
    assert TARGET.exists(), "shared-ui/app.js is missing; run scripts/build_app_js.py"
    current = TARGET.read_text(encoding="utf-8")
    assert current == concatenated_text(), (
        "shared-ui/app.js is stale vs shared-ui/ui/*.js; run scripts/build_app_js.py"
    )


def test_ui_dir_ships_every_ordered_module_and_no_strays():
    from scripts.build_app_js import UI_DIR, UI_MODULE_ORDER

    on_disk = sorted(p.stem for p in UI_DIR.glob("*.js"))
    assert on_disk == sorted(UI_MODULE_ORDER), (
        f"ui module set drifted: on disk {on_disk}, order {sorted(UI_MODULE_ORDER)}"
    )
