"""Model chip backend (M-P1 G6): model/provider from profile config, no keys."""
import json

from tests.conftest import make_client


def test_returns_model_and_provider(tmp_path, monkeypatch):
    cfg = tmp_path / "config.yaml"
    cfg.write_text("model:\n  default: auto/best-free\n  provider: omniroute\n  api_key: [REDACTED]\n", encoding="utf-8")
    monkeypatch.setenv("HERMES_PROFILE_CONFIG", str(cfg))
    client, _ = make_client(tmp_path)
    body = client.get("/api/runtime/model").json()
    assert body == {"available": True, "model": "auto/best-free", "provider": "omniroute"}
    # never leak secrets even if present in the file
    assert "[REDACTED]" not in json.dumps(body)


def test_missing_config_is_fail_soft(tmp_path, monkeypatch):
    monkeypatch.setenv("HERMES_PROFILE_CONFIG", str(tmp_path / "nope.yaml"))
    client, _ = make_client(tmp_path)
    assert client.get("/api/runtime/model").json() == {"available": False}


def test_empty_model_is_unavailable(tmp_path, monkeypatch):
    cfg = tmp_path / "config.yaml"
    cfg.write_text("model:\n  default: ''\n  provider: omniroute\n", encoding="utf-8")
    monkeypatch.setenv("HERMES_PROFILE_CONFIG", str(cfg))
    client, _ = make_client(tmp_path)
    assert client.get("/api/runtime/model").json() == {"available": False}
