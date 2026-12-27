"""Context classification/tier routes. Extracted mechanically from app.main create_app.

No behaviour change: routes, payloads and error details are identical.
Connection access goes through app.state.db_path (set by create_app)."""
from __future__ import annotations

import json

from fastapi import APIRouter, Request

from ..db import connect
from ..schemas import ContextClassifyRequest
from ..workspace import TIER_SEQUENCE, classify_context_tier


router = APIRouter()


@router.post("/api/context/classify")
def classify_context(body: ContextClassifyRequest, request: Request):
    """Preview which context tier a prompt would get. Used by the UI badge.

    Deterministic and LLM-free, so it is safe to call on every keystroke.
    """
    decision = classify_context_tier(body.prompt, override=body.context_tier)
    return {
        "tier": decision["tier"],
        "budget_tokens": decision["budget_tokens"],
        "override": decision["override"],
        "reason": decision["reason"],
        "signals": decision["signals"],
        "tiers": list(TIER_SEQUENCE),
    }

@router.get("/api/context/tier-stats")
def context_tier_stats(request: Request, limit: int = 100):
    """Observed tier distribution (dry-run data for tuning thresholds)."""
    with connect(request.app.state.db_path) as conn:
        rows = conn.execute(
            """SELECT payload_json FROM run_events
               WHERE type = 'context_tier_selected'
               ORDER BY id DESC LIMIT ?""",
            (max(1, min(limit, 1000)),),
        ).fetchall()
    counts: dict[str, int] = {}
    overrides = 0
    trimmed = 0
    total_chars = 0
    samples: list[dict[str, object]] = []
    for row in rows:
        try:
            payload = json.loads(row["payload_json"])
        except (json.JSONDecodeError, TypeError):
            continue
        tier = str(payload.get("tier") or "?")
        counts[tier] = counts.get(tier, 0) + 1
        overrides += 1 if payload.get("override") else 0
        trimmed += 1 if payload.get("trimmed") else 0
        total_chars += int(payload.get("rendered_chars") or 0)
        if len(samples) < 20:
            samples.append(payload)
    sampled = sum(counts.values())
    return {
        "sampled_runs": sampled,
        "counts": counts,
        "override_count": overrides,
        "trimmed_count": trimmed,
        "avg_rendered_tokens": (total_chars // 4 // sampled) if sampled else 0,
        "samples": samples,
    }
