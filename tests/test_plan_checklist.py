"""C3: plan.md rendered as a live checklist in the console progress box.

The run ticks `- [x]` in its plan.md artifact; the console re-reads it on
every progress refresh and renders checkmarks, turning "trust me, working"
into inspectable progress (Claude Code class todo checkpoints).
"""
import re

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP_JS = ROOT / "shared-ui" / "app.js"
INDEX = ROOT / "shared-ui" / "index.html"
STYLES = ROOT / "shared-ui" / "styles.css"
CONSOLE = ROOT / "shared-ui" / "ui" / "console.js"
WORKSPACE = ROOT / "app" / "workspace.py"


def test_console_has_plan_checklist_renderer():
    js = CONSOLE.read_text(encoding="utf-8")
    assert "refreshPlanChecklist" in js, "no plan checklist renderer in console"
    assert "data-plan-checklist" in js, "renderer never targets the holder"
    # Staleness guard: a late response for a previous run must not repaint.
    assert "activeRun.id !== runId" in js, "checklist fetch lacks run-id staleness guard"
    # It must re-read on every refresh, not once at boot.
    assert "refreshPlanChecklist(run)" in js, "checklist is not wired into renderProgressPanel"


def test_markdown_checkbox_parser_only_takes_checkbox_lines():
    js = CONSOLE.read_text(encoding="utf-8")
    start = js.index("function parsePlanChecklist(")
    body = js[js.index("{", start):js.index("\n  }", start)]
    # Checkbox regex present and keyed on [ ] / [x] markers (source escapes
    # the bracket as \[ so match the marker group literally).
    assert "( |x|X)" in body, "no checkbox line matcher"
    assert r"[-*]" in body, "no list-item prefix matcher"


def test_index_holder_and_css_exist():
    html = INDEX.read_text(encoding="utf-8")
    assert 'data-plan-checklist' in html, "holder missing from progress panel"
    assert 'data-plan-checklist' in html and 'hidden' in html, "holder must start hidden"
    css = STYLES.read_text(encoding="utf-8")
    assert ".plan-checklist" in css, "no checklist styling"
    # `hidden` must beat the flex display (pitfall: hidden loses to display).
    assert ".plan-checklist[hidden]" in css, "missing [hidden] display override"


def test_seeded_plan_md_is_a_checkbox_template():
    """New runs must seed checklist lines the renderer can show."""
    source = WORKSPACE.read_text(encoding="utf-8")
    assert "- [ ]" in source, "plan.md seed has no checkbox lines"
    assert "`- [ ]`" in source, "seed must not instruct ticking without format"
    assert "Označ hotové položky" in source, "agent must be told to tick live"


def test_seeded_plan_renders_and_ignores_prose(tmp_path):
    """The seed ships checkbox lines the console parser will pick up."""
    from app.workspace import create_run_artifacts

    run_dir = create_run_artifacts(tmp_path, 1, "some prompt", "work")
    plan = (run_dir / "plan.md").read_text(encoding="utf-8")
    items = [
        line for line in plan.splitlines()
        if re.match(r"^\s*[-*]\s+\[( |x|X)\]\s+", line)
    ]
    assert len(items) >= 3, "seed plan must ship at least 3 checkbox lines"
    # The instruction line must NOT be a checkbox (parser ignores prose).
    assert not any("Označ hotové položky" in line for line in items)
