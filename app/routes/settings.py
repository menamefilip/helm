"""Settings + health routes. Extracted mechanically from app.main create_app.

No behaviour change: routes, payloads and error details are identical.
Connection access goes through app.state.db_path (set by create_app)."""
from __future__ import annotations

import os
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request

from ..db import connect
from ..payloads import _set_app_setting, _settings_payload
from ..schemas import SettingsUpdate

router = APIRouter()


@router.get("/health")
def health():
    return {
        "status": "ok",
        "service": "helm-api",
        "env": os.getenv("HELM_ENV", "live"),
        "label": os.getenv("HELM_ENV_LABEL", "Helm"),
    }


@router.get("/api/runtime/model")
def runtime_model():
    # M-P1 G6: which model/provider the child runtime routes through.
    # Reads the Hermes profile config (model + provider only - never keys,
    # base_url or anything else). Fail-soft: any problem -> available:false.
    path = Path(os.environ.get(
        "HERMES_PROFILE_CONFIG",
        str(Path.home() / ".hermes" / "profiles" / "helmdev" / "config.yaml"),
    ))
    try:
        import yaml
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        model = ((data.get("model") or {}).get("default") or "").strip()
        provider = ((data.get("model") or {}).get("provider") or "").strip()
        if not model:
            return {"available": False}
        return {"available": True, "model": model, "provider": provider}
    except Exception:
        return {"available": False}


@router.get("/api/settings")
def get_settings(request: Request):
    with connect(request.app.state.db_path) as conn:
        return _settings_payload(conn)


@router.patch("/api/settings")
def update_settings(body: SettingsUpdate, request: Request):
    fields = body.model_dump(exclude_unset=True)
    if not fields:
        raise HTTPException(status_code=400, detail="No settings updates provided")
    with connect(request.app.state.db_path) as conn:
        if body.safety_policy_enabled is not None:
            conn.execute(
                "INSERT INTO app_settings(key, value, updated_at) VALUES ('safety_policy_enabled', ?, CURRENT_TIMESTAMP) ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = CURRENT_TIMESTAMP",
                ('1' if body.safety_policy_enabled else '0',),
            )
        if body.theme_id is not None:
            _set_app_setting(conn, "theme_id", body.theme_id)
        return _settings_payload(conn)
