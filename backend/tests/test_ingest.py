"""Pruebas del pipeline de ingesta (scripts/ingest.py).

Se valida la regla de negocio de filtrado: solo se indexan preguntas activas.
"""

import importlib.util
from pathlib import Path

import pandas as pd
import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "ingest.py"


@pytest.fixture(scope="module")
def ingest():
    spec = importlib.util.spec_from_file_location("ingest_script", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    ("valor", "esperado"),
    [
        (1, True),
        (1.0, True),
        (0, False),
        (0.0, False),
        ("1", True),
        ("0", False),
        (float("nan"), True),
        (None, True),
        ("texto", True),
    ],
)
def test_is_active(ingest, valor, esperado):
    assert ingest.is_active(valor) is esperado


def test_is_active_serie_pandas(ingest):
    serie = pd.Series([1, 0, None, float("nan")])
    assert [ingest.is_active(v) for v in serie] == [True, False, True, True]


def test_official_workbook_includes_reviewed_and_legacy_faqs():
    from collections import Counter
    from app.services.rag import get_index

    records = get_index().faqs
    assert Counter(faq.sheet for faq in records.values()) == {"Revisdas": 843, "preguntasfrecuentes": 191}
    assert records["Revisdas:1"].reviewed
    assert not records["preguntasfrecuentes:1"].reviewed


def test_yunus_answers_are_loaded_from_the_correct_column():
    from app.services.knowledge import EXCEL, YUNUS_AREAS, normalize, read_faqs

    snapshot = EXCEL.parent.parent / "snapshots" / EXCEL.name
    stat = snapshot.stat()
    records = read_faqs(snapshot, stat.st_mtime_ns, stat.st_size)
    yunus = [faq for faq in records if normalize(faq.unit) == "corporacion yunus"]
    assert len(yunus) == 49
    assert {normalize(faq.tags) for faq in yunus} == YUNUS_AREAS
    assert all(normalize(faq.text) not in YUNUS_AREAS for faq in yunus)
    assert next(faq for faq in yunus if faq.row_id == 825).text == "¡Claro que sí! Están abiertas a todo público."
