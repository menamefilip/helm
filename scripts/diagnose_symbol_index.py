#!/usr/bin/env python3
"""Diagnose WHY the M22 index misses most lookups.

Hypothesis to test: user prompts are high-level Slovak prose and almost never
contain the symbol names the agent later greps for. If true, keying the index
off the user prompt alone is structurally wrong, and no threshold tuning fixes
it -- the index has to be keyed off the symbols the agent is actually touching.
"""
from __future__ import annotations

import json
import re
import sqlite3
import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from app.workspace import _query_terms, load_symbol_index  # noqa: E402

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

# Every symbol that actually exists in the indexed sources.
REAL: set[str] = set()
for rel in ["app/main.py", "app/workspace.py", "app/db.py", "app/schemas.py",
            "shared-ui/app.js"]:
    p = REPO / rel
    if not p.exists():
        continue
    for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
        m = re.match(r"^\s*(?:async\s+)?(?:def|class)\s+(\w+)", line)
        if m:
            REAL.add(m.group(1).lower())
        m = re.match(r"^\s*(?:async\s+)?function\s+(\w+)", line)
        if m:
            REAL.add(m.group(1).lower())


def main() -> int:
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    rows = con.execute(
        "SELECT id, role, content, tool_calls FROM messages ORDER BY id"
    ).fetchall()

    last_user = ""
    n = 0
    sought_real = 0          # lookups hunting a symbol that exists in sources
    in_prompt = 0            # ... and named in the user prompt
    index_found = 0          # ... and surfaced by load_symbol_index
    missed_examples: list[tuple[str, str]] = []
    sym_freq: Counter[str] = Counter()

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
            blob = fn.get("arguments") or ""
            if not isinstance(blob, str):
                blob = json.dumps(blob)
            if not LOOKUP_RE.search(blob):
                continue

            n += 1
            syms = {
                s.lower() for s in SYM_RE.findall(blob)
                if s not in NOISE and not s.isupper()
            }
            real = syms & REAL
            if not real:
                continue
            sought_real += 1
            sym_freq.update(real)

            pterms = _query_terms(last_user)
            named = any(
                any(t == s or t in s or s in t for t in pterms) for s in real
            )
            if named:
                in_prompt += 1

            hits = {str(h["name"]).lower() for h in load_symbol_index(REPO, last_user)}
            if hits & real:
                index_found += 1
            elif len(missed_examples) < 6:
                missed_examples.append((
                    last_user[:70].replace("\n", " "),
                    ", ".join(sorted(real)[:3]),
                ))

    print("=" * 66)
    print("WHY THE INDEX MISSES -- DIAGNOSIS")
    print("=" * 66)
    print(f"lookup calls                      : {n}")
    print(f"  hunting a symbol that exists    : {sought_real}")
    if sought_real:
        print(f"  symbol named in USER prompt     : {in_prompt}"
              f"  ({in_prompt/sought_real*100:.0f}%)   <-- ceiling")
        print(f"  actually surfaced by index      : {index_found}"
              f"  ({index_found/sought_real*100:.0f}%)")
    print()
    print("Most-hunted real symbols:")
    for s, c in sym_freq.most_common(8):
        print(f"  {c:3d}x  {s}")
    print()
    print("Missed lookups (prompt -> symbol actually hunted):")
    for prompt, sym in missed_examples:
        print(f"  prompt: {prompt!r}")
        print(f"  hunted: {sym}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
