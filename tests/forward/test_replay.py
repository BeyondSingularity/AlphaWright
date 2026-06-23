"""Unit-тесты replay runner: детерминированно, офлайн и с ручной проверкой."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import pandas as pd

from backend.data.market_data import MarketData
from backend.forward.replay import ReplayConfig, run_replay


def _md(days: int, tickers: Sequence[str], lot_sizes: Sequence[int]) -> MarketData:
    """Минимальный ``MarketData``: ``run_replay`` читает только timestamps, tickers и lot_sizes."""
    n = len(tickers)
    dummy = np.zeros((days, n), dtype=np.float64)
    return MarketData(
        timestamps=pd.bdate_range("2024-01-01", periods=days),
        tickers=tuple(tickers),
        figis=tuple(f"figi-{t}" for t in tickers),
        sectors=tuple("" for _ in tickers),
        issue_sizes=tuple(0 for _ in tickers),
        lot_sizes=tuple(lot_sizes),
        open=dummy,
        high=dummy,
        low=dummy,
        close=dummy,
        volume=dummy,
    )


# Постоянный сигнал -> целевые веса [0.5, -0.5] каждый день без ограничения; цены постоянны.
_SIGNAL = np.array([[1.0, -1.0], [1.0, -1.0], [1.0, -1.0]])
_PRICES = np.array([[100.0, 200.0], [100.0, 200.0], [100.0, 200.0]])
_MD = _md(3, ["SBER", "GAZP"], [1, 1])
_UNCAPPED = ReplayConfig(cap=None)


def test_first_day_holds_nothing_then_executes_prior_signal() -> None:
    result = run_replay(_SIGNAL, _MD, _PRICES, _UNCAPPED)
    assert result.equity[0] == 1_000_000.0  # день 0: все в денежных средствах
    assert result.lots[0].tolist() == [0, 0]  # нет предыдущего сигнала для исполнения
    # день 1 исполняет сигнал дня 0: номинал ±500 тыс. -> 5000 / -2500 лотов.
    assert result.lots[1].tolist() == [5000, -2500]
    assert result.trades[1].tolist() == [5000, -2500]


def test_commission_and_carry_show_up_in_equity() -> None:
    result = run_replay(_SIGNAL, _MD, _PRICES, _UNCAPPED)
    # день 1: 1 млн − комиссия (0.3% × 1 млн оборота) = 997 000.
    assert result.equity[1] == 997_000.0
    # день 2: плата за перенос short по позиции около 500 тыс. (375 ₽)
    # плюс небольшая ребалансировка из-за дрейфа.
    assert result.equity[2] < result.equity[1]


def test_zero_aggressiveness_never_trades() -> None:
    result = run_replay(_SIGNAL, _MD, _PRICES, ReplayConfig(cap=None, aggressiveness=0.0))
    assert result.lots.sum() == 0
    assert result.trades.sum() == 0
    assert np.all(result.equity == 1_000_000.0)  # нет позиций и издержек


def test_replay_is_deterministic() -> None:
    a = run_replay(_SIGNAL, _MD, _PRICES, _UNCAPPED)
    b = run_replay(_SIGNAL, _MD, _PRICES, _UNCAPPED)
    assert np.array_equal(a.equity, b.equity)
    assert np.array_equal(a.lots, b.lots)


def test_values_and_cash_reconcile_to_equity() -> None:
    result = run_replay(_SIGNAL, _MD, _PRICES, _UNCAPPED)
    lot_sizes = np.asarray(_MD.lot_sizes, dtype=np.float64)
    marks = pd.DataFrame(_PRICES).ffill().to_numpy()  # цены оценки, которые использует run_replay
    # Стоимость по каждому активу равна signed lots × lot × mark, а части сходятся в целое.
    np.testing.assert_allclose(result.values, result.lots * lot_sizes * np.nan_to_num(marks))
    np.testing.assert_allclose(result.equity, result.cash + result.values.sum(axis=1))
    assert result.values.shape == (3, 2)
    assert result.cash.shape == (3,)


def test_no_print_day_is_untradeable_and_held() -> None:
    prices = _PRICES.copy()
    prices[2, 0] = np.nan  # у SBER нет цены 10:05 в день 2
    result = run_replay(_SIGNAL, _MD, prices, _UNCAPPED)
    # SBER нельзя переторговать в день 2, поэтому позиция дня 1 переносится без изменений.
    assert result.trades[2, 0] == 0
    assert result.lots[2, 0] == result.lots[1, 0]
