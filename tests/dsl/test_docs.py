"""Документация словаря DSL покрывает все встроенные элементы на обоих языках без лишних записей.

``backend/dsl/docs.py`` — единый источник описаний операторов и входов для prompt LLM
и endpoint ``GET /api/dsl/vocabulary``. Тест защищает его от расхождения с таблицами
сигнатур: нового оператора без описания или устаревшего описания для удаленного
оператора. Выполняется офлайн, на чистом Python.
"""

from __future__ import annotations

from backend.dsl.docs import INPUT_DOCS, OPERATOR_DOCS, render_signature
from backend.dsl.signatures import INPUTS, OPERATORS


def test_operator_docs_cover_every_signature() -> None:
    assert set(OPERATOR_DOCS) == set(OPERATORS)  # нет пропущенных описаний и лишних записей
    for name, doc in OPERATOR_DOCS.items():
        assert doc.meaning.en.strip(), name
        assert doc.meaning.ru.strip(), name
        assert doc.example.strip(), name


def test_input_docs_cover_every_input() -> None:
    assert set(INPUT_DOCS) == set(INPUTS)
    for name, doc in INPUT_DOCS.items():
        assert doc.meaning.en.strip(), name
        assert doc.meaning.ru.strip(), name


def test_render_signature() -> None:
    assert render_signature("delay") == "delay(Field, Scalar) → Field<Number>"
    assert render_signature("abs") == "abs(Number) → same shape as the input"
    assert render_signature("scale") == "scale(Field, [Scalar]) → Field<Number>"
    assert render_signature("correlation") == "correlation(Field, Field, Scalar) → Field<Number>"
