"""Pruebas del perímetro: geobloqueo y load shedding."""

import pytest
from fastapi.testclient import TestClient

from app.api import chat as chat_module
from app.config import settings
from app.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def fake_answer(monkeypatch):
    async def _answer(message: str) -> dict:
        return {"answer": f"eco: {message}"}

    monkeypatch.setattr(chat_module, "answer", _answer)
    monkeypatch.setattr(settings, "geo_blocking_enabled", False)
    monkeypatch.setattr(settings, "load_shedding_enabled", False)


def test_geo_blocking_allows_chile_and_blocks_other_countries(monkeypatch):
    monkeypatch.setattr(settings, "geo_blocking_enabled", True)
    monkeypatch.setattr(settings, "geoip_trust_header", True)
    monkeypatch.setattr(settings, "trusted_proxy_ips", "127.0.0.1")
    proxy = TestClient(app, client=("127.0.0.1", 43210))

    headers = {"X-Penalolin-Client-IP": "8.8.4.4", "CF-IPCountry": "US"}
    blocked = proxy.post("/api/chat", json={"message": "hola"}, headers=headers)
    assert blocked.status_code == 403
    assert "Chile" in blocked.json()["detail"]

    headers["CF-IPCountry"] = "CL"
    allowed = proxy.post("/api/chat", json={"message": "hola"}, headers=headers)
    assert allowed.status_code == 200

    health = client.get("/health", headers={"CF-IPCountry": "US"})
    assert health.status_code == 200

    direct = TestClient(app, client=("8.8.8.8", 43210))
    assert direct.get("/api/buildings", headers=headers).status_code == 403
    assert proxy.get("/api/buildings", headers={"CF-IPCountry": "CL"}).status_code == 403
    assert proxy.get("/api/buildings", headers={"X-Penalolin-Client-IP": "8.8.4.4"}).status_code == 403


def test_proxy_ip_is_used_for_quota(monkeypatch):
    monkeypatch.setattr(settings, "trusted_proxy_ips", "127.0.0.1")
    proxy = TestClient(app, client=("127.0.0.1", 43210))
    for _ in range(30):
        assert proxy.post("/api/chat", json={"message": "hola"}, headers={"X-Penalolin-Client-IP": "8.8.4.4"}).status_code == 200
    assert proxy.post("/api/chat", json={"message": "hola"}, headers={"X-Penalolin-Client-IP": "8.8.4.4"}).status_code == 429
    assert proxy.post("/api/chat", json={"message": "hola"}, headers={"X-Penalolin-Client-IP": "8.8.8.8"}).status_code == 200


def test_load_shedding_rejects_api_but_not_health(monkeypatch):
    monkeypatch.setattr(settings, "load_shedding_enabled", True)
    monkeypatch.setattr(settings, "max_inflight_requests", 0)

    rejected = client.post("/api/chat", json={"message": "hola"})
    assert rejected.status_code == 503
    assert rejected.headers["retry-after"] == str(max(1, settings.load_shed_retry_after))

    assert client.get("/health").status_code == 200
