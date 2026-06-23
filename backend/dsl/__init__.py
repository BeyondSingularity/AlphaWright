"""DSL для альфа-формул: текст → проверенное типизированное AST.

Фаза 2 — чистый этап компиляции: без рыночных данных и без вычисления формулы.
Публичные точки входа:

- :func:`parse` — текст → AST; при синтаксических ошибках вызывает :class:`DslParseError`.
- :func:`check` — AST → его :class:`DslType`; при ошибках типов вызывает :class:`DslTypeError`.
- :func:`compile_formula` — parse + проверка типов; возвращает проверенное AST.
- :func:`type_of` — выведенный тип текста формулы.
"""

from __future__ import annotations

from backend.dsl.ast_nodes import Expr
from backend.dsl.errors import DslError, DslParseError, DslTypeError
from backend.dsl.parser import parse
from backend.dsl.scope import EMPTY_SCOPE, Scope
from backend.dsl.signatures import DslType, Element, Shape
from backend.dsl.types import check


def compile_formula(text: str, scope: Scope = EMPTY_SCOPE) -> Expr:
    """Разбирает ``text`` и проверяет типы, возвращая проверенное AST.

    ``scope`` задаёт plugin-операторы и источники данных, доступные вызывающему коду.
    По умолчанию доступны только встроенные элементы.
    """
    ast = parse(text)
    check(ast, scope)
    return ast


def type_of(text: str, scope: Scope = EMPTY_SCOPE) -> DslType:
    """Разбирает ``text`` и выполняет проверку типов, возвращая проверенное AST."""
    return check(parse(text), scope)


__all__ = [
    "EMPTY_SCOPE",
    "DslError",
    "DslParseError",
    "DslType",
    "DslTypeError",
    "Element",
    "Expr",
    "Scope",
    "Shape",
    "check",
    "compile_formula",
    "parse",
    "type_of",
]
