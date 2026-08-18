#!/usr/bin/env python3
"""Sweep the M22 index gating to find a configuration that is a NET WIN.

Baseline measurement gave +0.2 % -- the index cost (~654 chars/prompt across
62 prompts) almost exactly cancelled the lookups it avoided. The diagnosis
showed the recall ceiling is 26 %: most lookups hunt symbols the user prompt
never names. So recall cannot be raised by tuning.

The remaining lever is PRECISION: stop paying for prompts where the index is
just guessing. This sweeps `min_score` (10 = exact symbol-name match only,
4 = substring match allowed) and `max_symbols`, and reports the net delta for
each so the choice is made on data rather than taste.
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


def chars(x: object) -> int:
    if x is None:
        return 0
    return len(x) if isinstance(x, str) else len(json.dumps(x, ensure_ascii=False))


def collect_lookups() -> list[dict]:
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    rows = con.execute(
        "SELECT id, role, content, tool_calls FROM messages ORDER BY id"
    ).fetchall()

    last_user = ""
    out: list[dict] = []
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
            paid = 0
            for j in range(i + 1, min(i + 6, len(rows))):
                if rows[j]["role"] == "tool":
                    paid += chars(rows[j]["content"])
                elif rows[j]["role"] == "assistant":
                    break
            out.append({
                "prompt": last_user,
                "syms": {
                    s.lower() for s in SYM_RE.findall(blob)
                    if s not in NOISE and not s.isupper()
                },
                "paid": paid,
            })
    return out


def evaluate(lookups: list[dict], min_score: int, max_symbols: int) -> dict:
    cache: dict[str, tuple[set[str], int]] = {}
    avoided = avoided_bytes = total = cost = 0
    for lk in lookups:
        total += int(lk["paid"])
        prompt = str(lk["prompt"])
        if prompt not in cache:
            hits = [
                h for h in load_symbol_index(REPO, prompt, max_symbols=max_symbols)
                if int(str(h["score"])) >= min_score
            ]
            cache[prompt] = (
                {str(h["name"]).lower() for h in hits},
                chars(render_symbol_index(hits)) if hits else 0,
            )
        names, c = cache[prompt]
        if names & set(lk["syms"]):
            avoided += 1
            avoided_bytes += int(lk["paid"])
    cost = sum(c for _, c in cache.values())
    return {
        "min_score": min_score,
        "max_symbols": max_symbols,
        "avoided": avoided,
        "avoided_bytes": avoided_bytes,
        "cost": cost,
        "net": avoided_bytes - cost,
        "total": total,
        "prompts_charged": sum(1 for _, c in cache.values() if c > 0),
        "prompts": len(cache),
    }


def main() -> int:
    lookups = collect_lookups()
    print(f"replaying {len(lookups)} lookup calls\n")
    header = (
        f"{'min_score':>9} {'max_sym':>7} {'avoided':>7} {'saved_B':>9} "
        f"{'cost_B':>8} {'net_B':>9} {'net%':>6} {'charged':>8}"
    )
    print(header)
    print("-" * len(header))
    best = None
    for min_score in (4, 10, 14, 20):
        for max_symbols in (4, 8, 12):
            r = evaluate(lookups, min_score, max_symbols)
            pct = r["net"] / r["total"] * 100 if r["total"] else 0.0
            print(
                f"{r['min_score']:>9} {r['max_symbols']:>7} {r['avoided']:>7} "
                f"{r['avoided_bytes']:>9,} {r['cost']:>8,} {r['net']:>+9,} "
                f"{pct:>+5.1f}% {r['prompts_charged']:>4}/{r['prompts']:<3}"
            )
            if best is None or r["net"] > best["net"]:
                best = r
    assert best is not None
    print()
    print(f"BEST: min_score={best['min_score']} max_symbols={best['max_symbols']}"
          f"  net={best['net']:+,} B"
          f"  (~{best['net']/3.6:,.0f} tokens)"
          f"  charged {best['prompts_charged']}/{best['prompts']} prompts")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
