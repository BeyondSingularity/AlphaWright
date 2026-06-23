"""Статический анализ глубины истории: арифметика по операторам и синхронизация с вычислителем.

Два уровня проверки:

- прямые проверки ``max_lookback`` на формулах с вручную рассчитанным прогревом:
  арифметика обходчика AST, вложенность, правила окон, перегрузка min/max и расширения;
- проверка синхронизации: корректные формулы вычисляются, после чего проверяется,
  что сигнал становится конечным ровно на строке ``max_lookback``. Это удерживает
  ``lookback.py`` и ``operators.py`` в согласованном состоянии.
"""

from __future__ import annotations

import math

import numpy as np
import pytest

from backend.dsl import compile_formula
from backend.dsl.ast_nodes import Call, Input, Number, Qualifier
from backend.evaluator import evaluate
from backend.evaluator.lookback import max_lookback, warmup_calendar_days
from tests.evaluator.helpers import random_market_data

# формула -> вручную рассчитанный прогрев: сколько торговых дней истории нужно до строки 0.
_CASES = {
    # история не нужна
    "close": 0,
    "rank(close)": 0,
    "max(rank(close), rank(open))": 0,  # второй аргумент Field -> поэлементно, без окна
    # производные входы
    "returns": 1,
    "adv20": 19,
    "adv30 - adv20": 29,
    # single windows
    "delay(close, 5)": 5,
    "delta(close, 7)": 7,
    "sum(close, 20)": 19,
    "stddev(close, 10)": 9,
    "ts_rank(close, 9)": 8,
    "decay_linear(close, 5)": 4,
    "correlation(open, volume, 10)": 9,
    "covariance(close, open, 6)": 5,
    "min(close, 5)": 4,  # второй аргумент константа -> временной min по окну 5
    # вложенность: прогревы складываются
    "delta(delay(close, 5), 5)": 10,  # разобранный пример
    "ts_rank(decay_linear(close, 5), 10)": 13,
    "delta(sum(close, 10), 3)": 12,
    "min(delay(close, 3), 5)": 7,  # ts-min с окном 5 поверх delay(.,3): 3 + (5-1)
    # pass-through операторы сохраняют прогрев аргумента без изменений
    "scale(delta(close, 4))": 4,
    "indneutralize(delay(close, 3), IndClass.sector)": 3,
    "signedpower(delta(close, 2), 0.5)": 2,
    # побеждает самая длинная ветка тернарного оператора
    "(close > delay(close, 4)) ? delta(close, 2) : sum(close, 6)": 5,
    # константные выражения и нецелые окна сворачиваются/округляются вниз как в вычислителе
    "delay(close, 2 + 3)": 5,
    "sum(close, 5.9)": 4,
}


@pytest.mark.parametrize(("formula", "expected"), _CASES.items())
def test_max_lookback_matches_hand_computation(formula: str, expected: int) -> None:
    assert max_lookback(compile_formula(formula)) == expected


def test_plugin_call_is_treated_as_windowless() -> None:
    """Оператор расширения непрозрачен: сам он ничего не добавляет, но его аргументы учитываются."""
    ns = Qualifier(lib="ta")
    windowless = Call("rsi", (Input("close"), Number(5.0)), namespace=ns)
    assert max_lookback(windowless) == 0
    over_windowed_arg = Call("rsi", (Call("delay", (Input("close"), Number(5.0))),), namespace=ns)
    assert max_lookback(over_windowed_arg) == 5


def test_warmup_calendar_days_overprovisions_and_zeroes() -> None:
    assert warmup_calendar_days(0) == 0
    # ×1.5 для перехода от торговых дней к календарным, плюс буфер на праздники.
    assert warmup_calendar_days(10) == math.ceil(10 * 1.5) + 14
    assert warmup_calendar_days(1) > 0


# --- проверка синхронизации: max_lookback совпадает с фактическим прогревом вычислителя ---

# Хорошо ведущие себя формулы: непрерывные, различающиеся входы, где единственный
# источник NaN — прогрев. Поэтому первая конечная строка должна быть ровно max_lookback.
# Настоящие NaN-альфы вроде #96 здесь не рассматриваются; они покрыты тестами вычислителя.
_SYNC_FORMULAS = [
    "delay(close, 5)",
    "delta(close, 7)",
    "sum(close, 20)",
    "stddev(close, 10)",
    "ts_rank(close, 9)",
    "decay_linear(close, 5)",
    "delta(delay(close, 5), 5)",
    "correlation(open, volume, 10)",
    "rank(close - delay(close, 1))",
    "adv20",
    "scale(delta(close, 4))",
    "indneutralize(delay(close, 3), IndClass.sector)",
]


@pytest.mark.parametrize("formula", _SYNC_FORMULAS)
def test_signal_becomes_finite_at_exactly_max_lookback(formula: str) -> None:
    ast = compile_formula(formula)
    lookback = max_lookback(ast)
    md = random_market_data(lookback + 10, 6, seed=4)
    signal = evaluate(ast, md)
    assert np.isfinite(signal[lookback]).all(), "row L must be fully valid (warm-up done)"
    if lookback > 0:
        assert np.isnan(signal[lookback - 1]).any(), "row L-1 must still be in warm-up"
