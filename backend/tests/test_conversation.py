
import asyncio

import pytest

from app.services import rag


@pytest.mark.parametrize("message", [
    "¿Si soy de otra comuna puedo asistir a las ferias laborales que organiza Yunus?",
    "¿Puedo ir a una feria laboral de Yunus si vivo en otra comuna?",
])
def test_yunus_job_fairs_return_the_published_answer(message):
    result = asyncio.run(rag.answer(message))
    assert result["intro"] == "¡Claro que sí! Están abiertas a todo público."
    assert result["sources"][0]["id"] == 825


def test_yunus_training_does_not_inherit_job_fair_eligibility():
    result = asyncio.run(rag.answer("¿Puedo postular a los cursos de Yunus si vivo en otra comuna?"))
    assert result["sources"][0]["id"] == 804
    assert "pueden variar caso a caso" in result["answer"]


def test_exact_contact_question_uses_the_municipal_faq():
    result = asyncio.run(rag.answer("¿Cómo contacto a Ecoparque en Peñalolén?"))
    assert result["sources"][0]["id"] == 129


def test_conflicting_reviewed_faqs_are_disclosed_and_referred():
    result = asyncio.run(rag.answer("¿Quiénes integran el Concejo Municipal de Peñalolén?"))
    assert {source["id"] for source in result["sources"]} == {320, 337}
    assert result["referral"] and not result["sections"]
    assert "respuestas distintas" in result["intro"]


@pytest.mark.parametrize("message", ["Hola", "¡Buenas tardes!", "Hola asistente", "Hola, buenas tardes"])
def test_greetings_are_a_conversation_not_a_referral(message):
    result = asyncio.run(rag.answer(message))
    assert result["intro"].startswith("¡Hola!") and "Peñalolín" in result["intro"]
    assert result["suggestions"] and not result["sources"]
    assert not result["referral"] and not result["buildings"]
    assert result["interaction_id"] is None


@pytest.mark.parametrize("message", ["Hola, ¿cómo estás?", "Buenas, ¿qué tal?", "Como estas?"])
def test_asking_how_the_assistant_is_gets_a_direct_reply(message):
    result = asyncio.run(rag.answer(message))
    assert "Bien, gracias por preguntar" in result["intro"]
    assert "Peñalolín" not in result["intro"]
    assert not result["referral"]


@pytest.mark.parametrize("message", ["¿Qué puedes hacer?", "Necesito ayuda", "Hola, ¿qué trámites hay?"])
def test_general_help_offers_official_questions(message):
    result = asyncio.run(rag.answer(message))
    assert "orientarte" in result["intro"]
    assert "licencia" in result["suggestions"][0]["question"]
    assert not result["referral"]


@pytest.mark.parametrize(
    ("message", "source_id"),
    [
        ("horario piscina", 4),
        ("renovar licencia", 255),
        ("como saco hora para renovar mi carnet de manejar", 340),
        ("pagar permiso del auto online", 791),
        ("precio permiso de circulasion", 788),
        ("talleres chimkowe", 519),
    ],
)
def test_brief_keywords_find_a_reviewed_faq(message, source_id):
    result = asyncio.run(rag.answer(message))
    assert result["sources"][0]["hoja"] == "Revisdas"
    assert result["sources"][0]["id"] == source_id
    assert not result["referral"]


@pytest.mark.parametrize("message", ["RSH", "carnet para manejar", "permiso online", "pagar permiso", "piscina", "donde reciclar"])
def test_incomplete_queries_ask_for_clarification(message):
    result = asyncio.run(rag.answer(message))
    assert "¿" in result["intro"]
    assert result["suggestions"] and not result["sources"]
    assert not result["referral"]


def test_greeting_with_a_question_keeps_the_answer_and_sources():
    result = asyncio.run(rag.answer("Hola, ¿cómo pago el permiso de circulación en línea?"))
    assert result["intro"].startswith("¡Hola!")
    assert result["sources"][0]["id"] == 791


@pytest.mark.parametrize("message", [
    "horario piscina durante feriado", "renovar licencia clase b en 2090",
    "¿Cuál es el estado de mi solicitud de licencia de conducir?",
])
def test_specific_unverified_qualifiers_never_receive_a_generic_faq_as_fact(message):
    result = asyncio.run(rag.answer(message))
    assert not result["sources"]
    assert result["referral"]


def test_broad_queries_outside_predefined_topics_offer_matching_questions():
    result = asyncio.run(rag.answer("becas"))
    assert result["suggestions"]
    assert all("beca" in option["question"].lower() for option in result["suggestions"])
    assert not result["sources"] and not result["referral"]


@pytest.mark.parametrize(("message", "subject"), [
    ("TAG", "tag"), ("multas TAG", "tag"), ("patentes comerciales", "patente"),
])
def test_topic_only_queries_offer_relevant_questions_before_answering(message, subject):
    result = asyncio.run(rag.answer(message))
    assert "Quizás quisiste decir" in result["intro"]
    assert len(result["suggestions"]) >= 2
    assert all(subject in option["question"].lower() for option in result["suggestions"])
    assert not result["sources"] and not result["actions"] and not result["referral"]
    confirmed = asyncio.run(rag.answer(result["suggestions"][0]["question"]))
    assert confirmed["sources"]


@pytest.mark.parametrize(("message", "detail"), [("horario", "recinto"), ("requisitos", "trámite"), ("trámites en línea", "en línea")])
def test_bare_intents_ask_for_the_procedure_or_place(message, detail):
    result = asyncio.run(rag.answer(message))
    assert detail in result["intro"]
    assert result["suggestions"] and not result["referral"]


@pytest.mark.parametrize("message", [
    "¿Quién eres?", "¿Cómo te llamas?", "Hola, ¿quién me responde?", "Como te llamass",
    "Cómo se lllama", "Puedes decirme tu nombre",
])
def test_assistant_identity_does_not_search_the_municipal_index(message, monkeypatch):
    def unexpected_lookup():
        pytest.fail("Una pregunta de identidad no debe consultar la base municipal")

    monkeypatch.setattr(rag, "available_index", unexpected_lookup)
    result = asyncio.run(rag.answer(message))
    assert "Soy Peñalolín" in result["intro"]
    assert not result["referral"] and not result["sources"]


@pytest.mark.parametrize(("message", "source_id"), [
    ("¿Cómo pago el permiso de ciruclación en línea?", 791),
    ("horario de la pisicna temperada", 4),
])
def test_fuzzy_retrieval_resolves_distinctive_typos(message, source_id):
    result = asyncio.run(rag.answer(message))
    assert result["sources"][0]["id"] == source_id
    assert result["match"]["method"] == "difusa"


@pytest.mark.parametrize("message", [
    "¿Dónde puedo contactar la OIRS?",
    "¿Qué medios tengo para comunicarte con la muni?",
    "¿Cuál es el correo de la muni?",
    "¿Cuál es el teléfono de la municipalidad?",
])
def test_contact_questions_use_published_channels(message):
    result = asyncio.run(rag.answer(message))
    assert result["referral"]["unit"].endswith("(OIRS)")
    assert result["actions"] and not result["sources"]
    assert "+56 2 2486 8000" in result["intro"]


def test_conversation_replies_vary_between_turns():
    replies = {asyncio.run(rag.answer("Hola"))["intro"] for _ in range(24)}
    assert len(replies) > 1


def test_contact_intent_does_not_hijack_a_topic_faq():
    result = asyncio.run(rag.answer("¿Cómo puedo contactar al equipo de reciclaje?"))
    assert result["sources"][0]["id"] == 126
    assert not result["referral"]


@pytest.mark.parametrize(("message", "source_id"), [
    ("¿Cuáles son las redes sociales oficiales de la Corporación Municipal de Deportes de Peñalolén?", 19),
    ("Qué ayudas sociales entrega la muni?", 359),
    ("Hay talleres para adultos mayores?", 345),
])
def test_general_paraphrases_connect_with_a_specific_faq(message, source_id):
    result = asyncio.run(rag.answer(message))
    assert result["sources"][0]["id"] == source_id
    assert not result["referral"]


@pytest.mark.parametrize("message", [
    "La muni tiene redes sociales?", "La muni tiene redes'",
    "¿Dónde encuentro las redes sociales de la muni?", "Tienen instagram?",
])
def test_municipal_social_accounts_are_distinct_from_sports(message):
    result = asyncio.run(rag.answer(message))
    assert result["actions"][0]["url"] == "https://www.instagram.com/penalolen/"
    assert not result["sources"]


def test_incomplete_contact_and_unscoped_price_ask_for_context():
    for message, expected in [
        ("A que telefono puedo llamar si", "¿Para qué trámite o situación necesitas el teléfono?"),
        ("Precio?", "¿De qué trámite, servicio o actividad quieres saber el precio?"),
    ]:
        result = asyncio.run(rag.answer(message))
        assert result["intro"] == expected
        assert not result["sources"] and not result["suggestions"]


def test_football_courts_point_to_the_municipal_sports_directory():
    result = asyncio.run(rag.answer("Donde hay canchas de futbol?"))
    assert result["actions"][0]["url"] == "https://deportespenalolen.cl/valores-arriendo-de-recintos/"
    assert not result["referral"]


def test_a_single_broad_word_still_offers_options_instead_of_asserting_a_faq():
    result = asyncio.run(rag.answer("becas"))
    assert result["suggestions"] and not result["sources"]


def test_new_recinto_has_a_published_address_and_navigation():
    result = asyncio.run(rag.answer("¿Dónde queda ChileAtiende?"))
    place, = result["buildings"]
    assert place["id"] == "chileatiende"
    assert "Las Torres 5555" in place["address"]
    assert not result["referral"]
