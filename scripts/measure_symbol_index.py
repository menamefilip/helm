#!/usr/bin/env python3
"""Measure the real token saving of the M22 prompt-targeted symbol index.

Method (replay, not estimate):
  1. Pull real assistant tool calls from the Hermes session DB.
  2. Keep only *lookup* calls: grep / sed -n / rg used to locate a symbol.
  3. For each, extract the symbol being hunted.
  4. Ask load_symbol_index() whether it would have answered that lookup
     from the user prompt that preceded it.
  5. Compare bytes: actual tool output consumed vs. index cost.

Reports coverage honestly: a lookup only counts as avoided if the index
actually surfaces that symbol, not merely if the symbol exists in the repo.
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
# Symbol-ish token inside a lookup command.
SYM_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]{3,}")
NOISE = {
    "grep", "rg", "sed", "search_files", "true", "false", "null", "None",
    "head", "tail", "echo", "cat", "python3", "bash", "then", "else", "done",
    "include", "type", "path", "pattern", "output_mode", "content", "files",
    "home", "filip", "bob", "workspace", "app", "tests", "docs", "scripts",
    "shared", "index", "line", "count", "limit", "offset", "recursive",
}


def chars(x: object) -> int:
    if x is None:
        return 0
    if isinstance(x, str):
        return len(x)
    return len(json.dumps(x, ensure_ascii=False))


def main() -> int:
    if not DB.exists():
        print(f"no session DB at {DB}")
        return 1

    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    rows = con.execute(
        "SELECT id, role, content, tool_calls FROM messages ORDER BY id"
    ).fetchall()

    last_user = ""
    lookups: list[dict[str, object]] = []

    for i, r in enumerate(rows):
        role = r["role"]
        if role == "user":
            last_user = r["content"] or ""
            continue
        if role != "assistant" or not r["tool_calls"]:
            continue
        try:
            calls = json.loads(r["tool_calls"])
        except Exception:
            continue
        if not isinstance(calls, list):
            continue

        for c in calls:
            fn = (c.get("function") or {}) if isinstance(c, dict) else {}
            name = fn.get("name") or ""
            args = fn.get("arguments") or ""
            if name not in {"terminal", "search_files", "read_file"}:
                continue
            blob = args if isinstance(args, str) else json.dumps(args)
            if not LOOKUP_RE.search(blob):
                continue

            # Cost actually paid: the tool result that followed.
            paid = 0
            for j in range(i + 1, min(i + 6, len(rows))):
                if rows[j]["role"] == "tool":
                    paid += chars(rows[j]["content"])
                elif rows[j]["role"] == "assistant":
                    break

            syms = {
                s for s in SYM_RE.findall(blob)
                if s not in NOISE and not s.isupper()
            }
            lookups.append({
                "prompt": last_user,
                "syms": syms,
                "paid": paid,
            })

    if not lookups:
        print("no lookup calls found")
        return 1

    avoided = 0
    avoided_bytes = 0
    total_bytes = 0
    index_cost = 0
    prompts_seen: dict[str, int] = {}

    for lk in lookups:
        total_bytes += int(str(lk["paid"]))
        prompt = str(lk["prompt"])
        if prompt not in prompts_seen:
            hits = load_symbol_index(REPO, prompt)
            prompts_seen[prompt] = chars(render_symbol_index(hits))
            index_cost += prompts_seen[prompt]
            lk["_hits"] = hits
        hits = load_symbol_index(REPO, prompt)
        names = {str(h["name"]).lower() for h in hits}
        syms = {s.lower() for s in lk["syms"]}  # type: ignore[union-attr]
        if names & syms:
            avoided += 1
            avoided_bytes += int(str(lk["paid"]))

    n = len(lookups)
    print("=" * 62)
    print("M22 SYMBOL INDEX -- REPLAY MEASUREMENT")
    print("=" * 62)
    print(f"lookup tool calls replayed : {n}")
    print(f"distinct prompts           : {len(prompts_seen)}")
    print(f"bytes consumed by lookups  : {total_bytes:,}")
    print()
    print(f"lookups index would answer : {avoided} / {n}  ({avoided/n*100:.0f}%)")
    print(f"bytes those lookups cost   : {avoided_bytes:,}")
    print(f"index cost for all prompts : {index_cost:,}")
    net = avoided_bytes - index_cost
    print(f"net byte delta             : {net:+,}")
    if total_bytes:
        print(f"net saving vs lookup cost  : {net/total_bytes*100:+.1f}%")
    print(f"~tokens saved (chars/3.6)  : {net/3.6:,.0f}")
    print()
    zero = sum(1 for v in prompts_seen.values() if v == 0)
    print(f"prompts costing 0 chars    : {zero} / {len(prompts_seen)}"
          f"  (chat prompts stay free)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
