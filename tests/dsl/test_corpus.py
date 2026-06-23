"""Приемочный тест: все 101 Formulaic Alphas разбираются и проходят проверку типов.

Корпус в ``alphas_101.txt`` представляет собой дословное приложение A.1 из статьи
Kakushadze (2015), извлеченное из исходного PDF; см. заголовок этого файла. Это
критерий №1 этапа 2: DSL является строгим надмножеством стандартной для области
нотации.
"""

from __future__ import annotations

import pytest

from backend.dsl import compile_formula, type_of
from backend.dsl.signatures import Shape
from tests.corpus import load_alphas

ALPHAS: dict[int, str] = load_alphas()


def test_corpus_is_complete() -> None:
    assert sorted(ALPHAS) == list(range(1, 102))


@pytest.mark.parametrize("n", sorted(ALPHAS))
def test_alpha_parses_and_typechecks(n: int) -> None:
    compile_formula(ALPHAS[n])  # выбрасывает ошибку при синтаксической ошибке или ошибке типов
    # Каждый alpha является сигналом по всей вселенной инструментов: Field, а не простой скаляр.
    assert type_of(ALPHAS[n]).shape is Shape.FIELD
