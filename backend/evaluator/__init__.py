"""Модуль вычисления: типизированное AST + рыночные данные → одна матрица сигнала T×N.

Публичный интерфейс фазы 3, следующей после этапа компиляции фазы 2:

    from backend.dsl import compile_formula
    from backend.evaluator import evaluate

    signal = evaluate(compile_formula("rank(close - delay(close, 1))"), market_data)

Модуль вычисления является **чистым**: он ничего не знает о деньгах, весах
портфеля или издержках — это относится к фазе 4. Он только обходит дерево
(``runtime.evaluate``) в контексте данных (``EvalContext``) и возвращает сигнал
как массив ``(T, N)``.
"""

from __future__ import annotations

import numpy as np

from backend.data.market_data import MarketData
from backend.dsl.ast_nodes import Expr
from backend.evaluator.context import EvalContext
from backend.evaluator.runtime import evaluate as _evaluate_node
from backend.plugins.registry import PluginRegistry
from backend.types import Field


def evaluate(ast: Expr, market_data: MarketData, registry: PluginRegistry | None = None) -> Field:
    """Вычисляет типизированное AST альфа-формулы на ``market_data`` и возвращает сигнал ``(T, N)``.

    Настоящие альфа-формулы вычисляются в Field. Вырожденная формула со скалярным
    значением расширяется до полной формы ``(T, N)``, чтобы контракт функции был
    единым. ``registry`` предоставляет plugin-операторы и plugin-источники данных
    для формулы, которая на них ссылается; это тот же registry, который использовался
    как scope на этапе компиляции.
    """
    ctx = EvalContext(market_data, registry)
    with np.errstate(divide="ignore", invalid="ignore"):
        result = _evaluate_node(ast, ctx)
    if isinstance(result, np.ndarray):
        return result
    return np.full(market_data.shape, result, dtype=np.float64)


__all__ = ["EvalContext", "evaluate"]
