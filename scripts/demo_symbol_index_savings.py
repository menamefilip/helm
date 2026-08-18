#!/usr/bin/env python3
"""Show the 22 real lookups the index replaces, with their actual byte cost.

Not a synthetic demo: these are genuine grep/sed calls pulled from
~/.hermes/state.db, paired with the tool output they actually consumed.
"""
from __future__ import annotations

import json
import re
import sqlite3
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from app.workspace import load_symbol_index, render_symbol_index  # noqa: E402

DB = Path.home() / ".hermes" / "state.db"
LOOKUP_RE = re.compile(r"\b(grep|rg|sed\s+-n|search_files)\b")
SYM_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]{3,}")
NOISE = {
    "grep", "rg", "sed", "search_files", "true", "false", "null", "None",
    "head", "tail", "echo", "cat", "python3", "bash", "then", "else", "done",
    "include", "type", "path", "pattern", "output_mode", "content", "files",
    "home", "filip", "bob", "workspace", "app", "tests", "docs", "scripts",
    "shared", "index", "line", "count", "limit", "offset", "recursive",
}


def main() -> int:
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    rows = con.execute(
        "SELECT id, role, content, tool_calls FROM messages ORDER BY id"
    ).fetchall()

    last_user = ""
    shown = 0
    total_paid = 0
    total_index = 0
    seen_prompts: set[str] = set()

    for i, r in enumerate(rows):
        if r["role"] == "user":
            last_user = r["content"] or ""
            continue
        if r["role"] != "assistant" or not r["tool_calls"]:
            continue
        try:
            calls = json.loads(r["tool_calls"])
        except Exception:
            continue
        if not isinstance(calls, list):
            continue

        for c in calls:
            fn = (c.get("function") or {}) if isinstance(c, dict) else {}
            if fn.get("name") not in {"terminal", "search_files", "read_file"}:
                continue
            raw = fn.get("arguments") or ""
            blob = raw if isinstance(raw, str) else json.dumps(raw)
            if not LOOKUP_RE.search(blob):
                continue

            syms = {
                s.lower() for s in SYM_RE.findall(blob)
                if s not in NOISE and not s.isupper()
            }
            hits = load_symbol_index(REPO, last_user)
            names = {str(h["name"]).lower() for h in hits}
            if not (names & syms):
                continue

            paid = 0
            for j in range(i + 1, min(i + 6, len(rows))):
                if rows[j]["role"] == "tool":
                    paid += len(rows[j]["content"] or "")
                elif rows[j]["role"] == "assistant":
                    break

            idx_cost = 0
            if last_user not in seen_prompts:
                seen_prompts.add(last_user)
                idx_cost = len(render_symbol_index(hits))

            total_paid += paid
            total_index += idx_cost
            shown += 1
            if shown > 6:
                continue

            try:
                cmd = json.loads(blob).get("command") or json.loads(blob).get("pattern", "")
            except Exception:
                cmd = blob[:90]
            print(f"--- lookup #{shown} " + "-" * 46)
            print(f"prompt : {last_user[:64].replace(chr(10), ' ')!r}")
            print(f"command: {str(cmd)[:90]}")
            print(f"PAID   : {paid:,} chars of tool output")
            print(f"replaced by: {sorted(names & syms)}")
            print()

    print("=" * 62)
    print(f"lookups the index answers : {shown}")
    print(f"chars those lookups cost  : {total_paid:,}")
    print(f"chars the index costs     : {total_index:,}")
    print(f"net saved                 : {total_paid - total_index:+,} chars")
    print(f"                          ≈ {(total_paid - total_index)/3.6:,.0f} tokens")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
