"""Pruebas de integración del contrato HTTP (app/api/chat.py + app/main.py).

El servicio RAG se reemplaza por un doble de prueba: no se carga el modelo de
embeddings ni se invoca un LLM real.
"""

import pytest
from fastapi.testclient import TestClient

from app.api import chat as chat_module
from app.config import settings
from app.main import app
from app.services import rag

client = TestClient(app)


@pytest.fixture(autouse=True)
def fake_answer(monkeypatch):
    async def _answer(message: str) -> dict:
        return {
            "answer": f"eco: {message}",
            "sources": [{"id": 1, "pregunta": "P", "direccion": "D"}],
        }

    monkeypatch.setattr(chat_module, "answer", _answer)


def test_health_ok():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_chat_ok_y_normaliza_espacios():
    r = client.post("/api/chat", json={"message": "  hola   mundo  "})
    assert r.status_code == 200
    body = r.json()
    assert body["answer"] == "eco: hola mundo"
    assert body["sources"][0]["pregunta"] == "P"


def test_conversation_keeps_the_topic_and_recovers_the_tag_payment_link(monkeypatch):
    monkeypatch.setattr(chat_module, "answer", rag.answer)

    def ask(message, session="conversation-regression"):
        response = client.post("/api/chat", json={"message": message, "session_id": session})
        assert response.status_code == 200
        return response.json()

    ask("¿Cómo puedo obtener o renovar mi licencia de conducir?")
    assert ask("Como te llamass")["intro"] == "Soy Peñalolín."
    mood = ask("Como estas?")["intro"]
    assert mood.startswith("Bien, gracias") and "Hola" not in mood and "Peñalolín" not in mood
    payment = ask("Quiero que me digas como puedo pagar mis multas de tag")
    official = {"label": "Pagar multas TAG en línea", "url": rag.TAG_FINE_PAYMENT_LINK}
    assert payment["actions"][0] == official
    assert "Realizar Trámite" in payment["intro"]
    assert "proexsi.cl" not in str(payment)
    assert "Peñalolín" not in ask("Hola de nuevo")["intro"]

    assert not ask("Ese link no me sirve", session="another-conversation")["actions"]
    follow_up = ask("Ese link no me sirve")
    assert follow_up["actions"] == [official, {"label": "Abrir Portal de Pagos", "url": rag.MUNICIPAL_PAYMENTS}]
    assert "multas TAG" in follow_up["intro"] and "no aparece" in follow_up["intro"]
    assert ask("La página no carga")["actions"] == follow_up["actions"]
    assert ask("No aparece mi multa")["referral"]["unit"].startswith("Dirección de Tránsito")
    assert ask("¿Y por internet?")["actions"] == [official]

    ask("¿Cómo puedo pagar mi permiso de circulación en línea?")
    assert "permiso de circulación" in ask("Como puedo hacer")["intro"]
    assert ask("¿Y cuánto cuesta?")["sources"][0]["id"] == 788
    assert official not in ask("Ese link no me sirve")["actions"]


def test_mensaje_vacio_rechazado():
    assert client.post("/api/chat", json={"message": ""}).status_code == 422


def test_map_services_have_an_answer_from_a_faq_or_an_official_channel(monkeypatch):
    monkeypatch.setattr(chat_module, "answer", rag.answer)
    expected = {
        "cav": [255, 791, 181], "san-luis": [480, None, None],
        "consistorial": [None, None], "chimkowe": [519], "piscina": [1],
        "chileatiende": [None], "caf": [None], "yunus": [816, 826, 807],
        "adulto-mayor": [345], "orientales": [623, 588, 258], "bodega": [],
        "mediacion": [400], "juzgado": [None, 794], "kintun": [356], "registro-civil": [259, None],
    }

    catalog = client.get("/api/buildings").json()
    assert {building["id"] for building in catalog} == set(expected)
    for building in catalog:
        services = building["service_questions"]
        assert [service["label"] for service in services] == building["services"]
        for service, faq_id in zip(services, expected[building["id"]], strict=True):
            response = client.post("/api/chat", json={"message": service["question"]})
            assert response.status_code == 200
            body = response.json()
            assert not body["suggestions"] or body["referral"], service
            if faq_id is not None:
                assert [source["id"] for source in body["sources"]] == [faq_id], service
            else:
                assert any(place["id"] == building["id"] for place in body["buildings"]), service
                assert body["actions"], service


def test_mensaje_demasiado_largo_rechazado():
    assert client.post("/api/chat", json={"message": "x" * 1001}).status_code == 422


def test_rate_limit_bloquea_peticion_31():
    for i in range(30):
        r = client.post("/api/chat", json={"message": f"consulta {i}"})
        assert r.status_code == 200, f"falló en la petición {i + 1}"
    r = client.post("/api/chat", json={"message": "una más"})
    assert r.status_code == 429
    assert "Demasiadas solicitudes" in r.json()["detail"]
    assert 1700 <= int(r.headers["retry-after"]) <= 1800


def test_turnstile_habilitado_sin_secreto_devuelve_503(monkeypatch):
    monkeypatch.setattr(settings, "turnstile_enabled", True)
    monkeypatch.setattr(settings, "turnstile_secret_key", "")
    assert client.post("/api/chat", json={"message": "hola", "turnstile_token": "token"}).status_code == 503


def test_turnstile_habilitado_sin_token_devuelve_400(monkeypatch):
    monkeypatch.setattr(settings, "turnstile_enabled", True)
    monkeypatch.setattr(settings, "turnstile_secret_key", "secret")
    r = client.post("/api/chat", json={"message": "hola"})
    assert r.status_code == 400
    assert r.json()["detail"] == "Captcha inválido"


def test_turnstile_token_invalido_devuelve_400(monkeypatch):
    async def _verify(token, ip=None):
        return False

    monkeypatch.setattr(settings, "turnstile_enabled", True)
    monkeypatch.setattr(settings, "turnstile_secret_key", "secret")
    monkeypatch.setattr(chat_module, "verify_turnstile", _verify)
    r = client.post("/api/chat", json={"message": "hola", "turnstile_token": "malo"})
    assert r.status_code == 400


def test_turnstile_token_valido_permite_paso(monkeypatch):
    async def _verify(token, ip=None):
        return True

    monkeypatch.setattr(settings, "turnstile_enabled", True)
    monkeypatch.setattr(settings, "turnstile_secret_key", "secret")
    monkeypatch.setattr(chat_module, "verify_turnstile", _verify)
    r = client.post("/api/chat", json={"message": "hola", "turnstile_token": "ok"})
    assert r.status_code == 200
    assert r.json()["answer"] == "eco: hola"
