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

    blocked = client.post("/api/chat", json={"message": "hola"}, headers={"CF-IPCountry": "US"})
    assert blocked.status_code == 403
    assert "Chile" in blocked.json()["detail"]

    allowed = client.post("/api/chat", json={"message": "hola"}, headers={"CF-IPCountry": "CL"})
    assert allowed.status_code == 200

    health = client.get("/health", headers={"CF-IPCountry": "US"})
    assert health.status_code == 200


def test_load_shedding_rejects_api_but_not_health(monkeypatch):
    monkeypatch.setattr(settings, "load_shedding_enabled", True)
    monkeypatch.setattr(settings, "max_inflight_requests", 0)

    rejected = client.post("/api/chat", json={"message": "hola"})
    assert rejected.status_code == 503
    assert rejected.headers["retry-after"] == str(max(1, settings.load_shed_retry_after))

    assert client.get("/health").status_code == 200
