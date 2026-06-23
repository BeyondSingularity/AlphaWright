"""Проверка эквивалентности сигналов в бенчмарке: офлайн, только вычислитель, без LLM.

Это автоматически оцениваемое ядро проверки соответствия в NL→DSL-бенчмарке, поэтому
для него есть CI-тест, хотя сам бенчмарк с вызовами LLM запускается вручную.
"""

from __future__ import annotations

from scripts.llm_benchmark import _synthetic_md, signals_equivalent


def test_equivalent_formulas_match() -> None:
    md = _synthetic_md(60, 8)
    # один и тот же сигнал, записанный по-разному
    assert signals_equivalent(
        "rank(close - delay(close, 1))", "rank(-1 * (delay(close, 1) - close))", md
    )


def test_positive_rescale_is_equivalent() -> None:
    md = _synthetic_md(60, 8)
    # слой портфеля нормализует масштаб, поэтому положительный множитель считается эквивалентным
    assert signals_equivalent("close - delay(close, 1)", "2 * (close - delay(close, 1))", md)


def test_sign_flip_is_not_equivalent() -> None:
    md = _synthetic_md(60, 8)
    # long против short: противоположная стратегия
    assert not signals_equivalent(
        "rank(close - delay(close, 1))", "rank(delay(close, 1) - close)", md
    )


def test_different_strategies_are_not_equivalent() -> None:
    md = _synthetic_md(60, 8)
    assert not signals_equivalent("rank(close)", "rank(stddev(returns, 20))", md)
