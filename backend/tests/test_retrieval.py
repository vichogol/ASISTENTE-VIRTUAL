
from app.config import settings
from app.services import retrieval, vector_store
from app.services.knowledge import FAQ


def record_faq():
    return FAQ("Revisdas:1", 1, "Revisdas", True, "Horario cursos piscina temperada intensiva natación infancia verano",
               "Corporación Deportes", "", "", ("Consulta la programación municipal.",), ())


def test_reviewed_promotion_recovers_a_nearby_formulation_with_independent_evidence():
    faq = record_faq()
    engine = retrieval.Retriever((faq,), "fixture")
    question = "Horario cursos piscina temperada profesores"
    assert retrieval.confident_match(engine.rank(question, {})) is None
    learned = {faq.key: .68}
    match = retrieval.confident_match(engine.rank(question, learned))
    assert match and match.faq == faq and match.method == "aprendida"
    assert retrieval.confident_match(engine.rank("Costo cursos piscina temperada profesores", learned)) is None


def test_semantic_similarity_checks_workbook_and_model_versions(monkeypatch):
    monkeypatch.setattr(settings, "semantic_search", True)
    monkeypatch.setattr(vector_store, "embed", lambda texts: [[.1, .2]])

    class Collection:
        metadata = {"faq_revision": "actual", "embedding_model": settings.embedding_model}

        @staticmethod
        def count():
            return 1

        @staticmethod
        def query(query_embeddings, n_results):
            assert query_embeddings == [[.1, .2]] and n_results == 1
            return {"ids": [["Revisdas:1"]], "distances": [[.25]]}

    monkeypatch.setattr(vector_store, "get_collection", lambda revision: Collection())
    assert retrieval.vector_scores("pregunta", "actual") == {"Revisdas:1": .75}
    assert retrieval.vector_scores("pregunta", "otro") == {}


def test_retrieval_uses_known_colloquial_paraphrase():
    from app.services.rag import get_index

    ranked = get_index().rank("¿Cuándo abren las horas para renovar mi carnet de manejar?", {})
    result = retrieval.confident_match(ranked)
    assert result and result.faq.key == "Revisdas:287" and result.method in {"foco", "similar"}


def test_tag_fine_query_connects_to_the_reviewed_faq():
    from app.services.rag import get_index

    engine = get_index()
    ranked = engine.rank("como puedo ver mis multas de tag", {})
    result = retrieval.confident_match(ranked)

    assert result and result.faq.key == "Revisdas:262"
    assert result.faq.question == "¿Cómo puedo saber si tengo multas de TAG?"


def test_juzgado_delay_question_does_not_fall_back_to_tag_fines():
    from app.services.rag import get_index
    from app.services.reasoning import _best_candidate, _known_terms
    from app.services.retrieval import topic_expansion, tokens

    engine = get_index()
    question = "Porque se tardan tanto las multas desde el juzgado de policia local?"
    ranked = engine.rank(question, {})
    result = retrieval.confident_match(ranked)
    local_terms = _known_terms(topic_expansion(tokens(question), engine.stem_frequency), engine)
    reasoned = _best_candidate(question, engine, local_terms, ranked)

    assert result and result.faq.key in {"Revisdas:313", "Revisdas:335"}
    assert result.faq.key != "Revisdas:262"
    assert reasoned and reasoned.faq.key in {"Revisdas:313", "Revisdas:335"}


def test_contextual_reasoning_connects_disability_benefits_to_housing_subsidy():
    from app.services.rag import get_index
    from app.services.reasoning import _best_candidate, _known_terms
    from app.services.retrieval import topic_expansion, tokens

    engine = get_index()
    question = "Hay algun beneficio para la gente con discapacidad?"
    ranked = engine.rank(question, {})
    expanded = topic_expansion(tokens(question), engine.stem_frequency)
    result = _best_candidate(question, engine, _known_terms(expanded, engine), ranked)

    assert result and result.faq.key == "Revisdas:417"
