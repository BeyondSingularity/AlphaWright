"""Сквозные тесты вычислителя: исправление поперечного ранжирования, обработка NaN,
pandas-оракул для реальных альфа-факторов, весь корпус и ограничение производительности.

Оракул намеренно реализован независимо на pandas (``rolling``/``rank``) для нескольких
альфа-факторов Kakushadze. Поэтому ошибка в NumPy-ядре, которую не поймают тесты
отдельных операторов, проявится при сравнении с другим вычислительным движком.
"""

from __future__ import annotations

import time
from collections.abc import Callable

import numpy as np
import pandas as pd
import pytest

from backend.data.market_data import MarketData
from backend.dsl import compile_formula
from backend.evaluator import evaluate
from tests.corpus import load_alphas
from tests.evaluator.helpers import make_market_data, random_market_data

ALPHAS = load_alphas()


# --- главное: ранжирование выполняется поперечно -----------------------------


def test_rank_runs_across_the_row_not_the_column() -> None:
    """Главная проверка этапа 3: rank сравнивает инструменты в один момент времени."""
    close = np.array([[100.0, 200.0, 500.0], [102.0, 199.0, 510.0]])
    md = make_market_data(close)
    sig = evaluate(compile_formula("rank(close)"), md)
    # Строка 1: цены закрытия 102 < 199 < 510 -> процентные ранги по возрастанию 1/3, 2/3, 3/3.
    np.testing.assert_allclose(sig[1], [1 / 3, 2 / 3, 1.0])


def test_nan_does_not_poison_the_cross_section() -> None:
    """Отсутствующий инструмент остается NaN и не сдвигает ранги остальных."""
    close = np.array([[10.0, np.nan, 30.0, 40.0]])  # по столбцу 1 нет свечи
    md = make_market_data(close)
    sig = evaluate(compile_formula("rank(close)"), md)
    assert np.isnan(sig[0, 1])  # пропуск остается пропуском
    # Три доступных инструмента ранжируются между собой (n=3): 1/3, 2/3, 3/3.
    np.testing.assert_allclose(sig[0, [0, 2, 3]], [1 / 3, 2 / 3, 1.0])


# --- независимый pandas-оракул -----------------------------------------------


def _frames(md: MarketData) -> dict[str, pd.DataFrame]:
    idx, cols = md.timestamps, list(md.tickers)

    def f(arr: np.ndarray) -> pd.DataFrame:
        return pd.DataFrame(arr, index=idx, columns=cols)

    shares = md.volume * np.asarray(md.lot_sizes, dtype=np.float64)
    return {
        "open": f(md.open),
        "high": f(md.high),
        "low": f(md.low),
        "close": f(md.close),
        "volume": f(shares),
    }


def _rank(df: pd.DataFrame) -> pd.DataFrame:
    return df.rank(axis=1, pct=True)


def _ts_rank(df: pd.DataFrame, d: int) -> pd.DataFrame:
    return df.rolling(d, min_periods=d).apply(lambda w: pd.Series(w).rank().iloc[-1] / d, raw=True)


def _corr(a: pd.DataFrame, b: pd.DataFrame, d: int) -> pd.DataFrame:
    return a.rolling(d, min_periods=d).corr(b)


def _adv(d: dict[str, pd.DataFrame], n: int) -> pd.DataFrame:
    """Скользящий n-дневный оборот в рублях (close × объем в акциях), oracle для ``advN``."""
    return (d["close"] * d["volume"]).rolling(n, min_periods=n).mean()


def _vwap(d: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Прокси ``(high + low + close) / 3``."""
    return (d["high"] + d["low"] + d["close"]) / 3.0


# Каждый oracle заново выводит альфа-фактор через pandas, следуя нашим документированным соглашениям
# Корреляция рангов намеренно отсутствует: pandas rolling.corr дает inf или очень
# малые значения в окнах с нулевой дисперсией, возникающих из-за связанных рангов.
# В таких местах наш NaN является корректным ответом, поэтому pandas именно там ненадежен как эталон
_ORACLES: dict[str, Callable[[dict[str, pd.DataFrame]], pd.DataFrame]] = {
    # #101 — чистая арифметика
    "((close - open) / ((high - low) + .001))": lambda d: (
        (d["close"] - d["open"]) / ((d["high"] - d["low"]) + 0.001)
    ),
    # #12 — delta, sign, объем в акциях
    "(sign(delta(volume, 1)) * (-1 * delta(close, 1)))": lambda d: (
        np.sign(d["volume"].diff(1)) * (-1 * d["close"].diff(1))
    ),
    # #6 — скользящая корреляция на исходных непрерывных входах
    "(-1 * correlation(open, volume, 10))": lambda d: -1 * _corr(d["open"], d["volume"], 10),
    # #4 — поперечный rank, затем временной ts_rank
    "(-1 * Ts_Rank(rank(low), 9))": lambda d: -1 * _ts_rank(_rank(d["low"]), 9),
    # #53 — вложенная арифметика, затем delta
    "(-1 * delta((((close - low) - (high - close)) / (close - low)), 9))": lambda d: (
        -1
        * ((((d["close"] - d["low"]) - (d["high"] - d["close"])) / (d["close"] - d["low"])).diff(9))
    ),
    # #33 — степень, затем поперечный rank
    "rank((-1 * ((1 - (open / close))^1)))": lambda d: _rank(
        -1 * ((1 - d["open"] / d["close"]) ** 1)
    ),
    # #41 — проверяет прокси vwap
    "(((high * low)^0.5) - vwap)": lambda d: np.sqrt(d["high"] * d["low"]) - _vwap(d),
    # #43 — проверяет adv20 и ts_rank
    "(ts_rank((volume / adv20), 20) * ts_rank((-1 * delta(close, 7)), 8))": lambda d: (
        _ts_rank(d["volume"] / _adv(d, 20), 20) * _ts_rank(-1 * d["close"].diff(7), 8)
    ),
}


@pytest.mark.parametrize("formula", list(_ORACLES))
def test_alpha_matches_independent_pandas_oracle(formula: str) -> None:
    md = random_market_data(120, 10, seed=7)
    got = evaluate(compile_formula(formula), md)
    want = _ORACLES[formula](_frames(md)).to_numpy()
    np.testing.assert_allclose(got, want, rtol=1e-6, atol=1e-9, equal_nan=True)


# --- весь корпус выполняется сквозным образом -------------------------------


def test_corpus_is_complete() -> None:
    assert sorted(ALPHAS) == list(range(1, 102))


@pytest.mark.parametrize("n", sorted(ALPHAS))
def test_every_alpha_evaluates(n: int) -> None:
    """Каждый из 101 альфа-фактора компилируется и сквозным образом вычисляется в сигнал (T, N).

    Это проверка связности: нет пропущенного оператора, ошибки обхода AST или ошибки
    формы массива. Наличие конечного сигнала у конкретного альфа-фактора зависит от
    данных и проверяется ниже агрегированно; здесь требуется только, чтобы формула
    выполнялась и имела правильную форму.
    """
    md = random_market_data(300, 10, seed=1)
    assert evaluate(compile_formula(ALPHAS[n]), md).shape == md.shape


def test_corpus_broadly_produces_signals() -> None:
    """На реалистичной вселенной почти все альфа-факторы дают конечный сигнал в последний день.

    Единственное ожидаемое исключение — #96: он содержит корреляцию двух ``ts_rank`` с
    короткими окнами. При политике распространения NaN это правомерно дает NaN, потому
    что постоянное окно ``ts_rank`` делает корреляцию неопределенной. Регрессия, при
    которой NaN начал бы заражать вычислитель, резко уменьшила бы это число.
    """
    md = random_market_data(500, 30, seed=3)
    finite = sum(
        bool(np.isfinite(evaluate(compile_formula(f), md)[-1]).any()) for f in ALPHAS.values()
    )
    assert finite >= 100


# --- ограничение производительности -----------------------------------------


def test_performance_is_sane() -> None:
    """Верхняя граница для регрессий, а не жесткий бюджет производительности.

    При T=1250 (5 лет) × N=50 типичный альфа-фактор вычисляется примерно за 0.2 с,
    а даже самые тяжелые формулы с длинными скользящими окнами и глубокой вложенностью
    остаются быстрее секунды. Для бэктеста, где вычисление выполняется один раз, этого
    достаточно. Первоначальная цель 500 мс была мягким черновым ориентиром; этот тест
    ловит только катастрофическую регрессию на порядки, с запасом, чтобы не давать
    нестабильных падений на медленном CI.
    """
    md = random_market_data(1250, 50, seed=11)
    # #98: вложенные decay_linear, correlation, ts_rank и ts_argmin — один из самых тяжелых случаев.
    ast = compile_formula(ALPHAS[98])
    start = time.perf_counter()
    evaluate(ast, md)
    assert (time.perf_counter() - start) < 3.0
