"""Движок: вручную проверенный P&L, однодневная задержка, перебор aggressiveness и история."""

from __future__ import annotations

import numpy as np

from backend.backtest.engine import BacktestConfig, run_backtest
from backend.execution.costs import ProportionalCost
from backend.portfolio.construction import target_weights
from tests.evaluator.helpers import make_market_data, random_market_data


def test_pnl_matches_hand_calculation() -> None:
    # N=2, T=3. Сигнал [2,1] каждый день -> целевые веса [+0.5, -0.5] (long S0, short S1).
    close = np.array([[100.0, 100.0], [110.0, 90.0], [121.0, 99.0]])
    md = make_market_data(close)
    signal = np.array([[2.0, 1.0], [2.0, 1.0], [2.0, 1.0]])
    cfg = BacktestConfig(
        capital=1e6,
        aggressiveness=1.0,
        cap=None,
        cost_model=ProportionalCost.from_tariff("investor"),
    )
    bt = run_backtest(signal, md, cfg)

    # Веса равны [+0.5, -0.5] каждый день; сделка есть только в день 0,
    # при входе в позицию, turnover = 1.0.
    # доходности: день 1 [+0.1, -0.1], день 2 [+0.1, +0.1].
    # gross[0]=0; gross[1]=0.5·0.1 + (−0.5)(−0.1)=0.1;
    # gross[2]=0.5·0.1 + (−0.5)·0.1=0.0.
    # издержки: день 0 = 0.003·1.0 = 0.003; дни 1,2 = 0, сделок нет.
    np.testing.assert_allclose(bt.gross_returns, [0.0, 0.1, 0.0], atol=1e-12)
    np.testing.assert_allclose(bt.costs, [0.003, 0.0, 0.0], atol=1e-12)
    np.testing.assert_allclose(bt.net_returns, [-0.003, 0.1, 0.0], atol=1e-12)
    np.testing.assert_allclose(bt.equity, 1e6 * np.array([0.997, 0.997 * 1.1, 0.997 * 1.1]))


def test_one_day_lag_no_look_ahead() -> None:
    # Сигнал меняется в день 1, поэтому удерживаемый портфель меняется. Ошибка
    # look-ahead, при которой доходность начисляется по портфелю текущего дня,
    # а не предыдущего, меняет знак P&L за день 1.
    close = np.array([[100.0, 100.0], [110.0, 90.0], [110.0, 90.0]])
    md = make_market_data(close)
    signal = np.array([[2.0, 1.0], [1.0, 2.0], [2.0, 1.0]])  # день 0 long S0; день 1 long S1
    bt = run_backtest(signal, md, BacktestConfig(cap=None, aggressiveness=1.0))
    # P&L за день 1 использует портфель дня 0 [+0.5,−0.5] и доходности дня 1
    # [+0.1,−0.1], что дает +0.1. Ошибочный портфель текущего дня [−0.5,+0.5] дал бы −0.1.
    assert np.isclose(bt.gross_returns[1], 0.1)


def test_warmup_rows_are_flat() -> None:
    close = np.array([[100.0, 100.0], [110.0, 90.0], [121.0, 99.0]])
    md = make_market_data(close)
    signal = np.array([[np.nan, np.nan], [np.nan, np.nan], [2.0, 1.0]])
    bt = run_backtest(signal, md, BacktestConfig(cap=None))
    # До появления сигнала нет ни позиции, ни сделки,
    # поэтому equity остается постоянной на протяжении прогрева.
    np.testing.assert_array_equal(bt.weights[:2], np.zeros((2, 2)))
    np.testing.assert_allclose(bt.equity[:2], bt.equity[0])


def test_result_carries_full_history() -> None:
    md = random_market_data(40, 6, seed=1)
    bt = run_backtest(md.close, md)
    t, n = md.shape
    assert bt.weights.shape == (t, n)
    assert bt.trades.shape == (t, n)
    assert bt.gross_returns.shape == (t,)
    assert bt.costs.shape == (t,)
    assert bt.net_returns.shape == (t,)
    assert bt.equity.shape == (t,)
    assert bt.tickers == md.tickers
    assert len(bt.timestamps) == t


def test_aggressiveness_sweep_trades_off_cost_for_tracking() -> None:
    md = random_market_data(80, 8, seed=2)
    signal = md.close
    alphas = [0.1, 0.3, 0.5, 1.0]
    targets = target_weights(signal, cap=None)

    turnovers, total_costs, tracking = [], [], []
    for a in alphas:
        bt = run_backtest(signal, md, BacktestConfig(cap=None, aggressiveness=a))
        turnovers.append(bt.metrics.avg_turnover)
        total_costs.append(bt.metrics.total_cost)
        tracking.append(float(np.mean(np.abs(bt.weights - targets).sum(axis=1))))

    # При росте α увеличиваются turnover и издержки, зато снижается tracking error:
    # при α=1 портфель точно следует идеальным целевым весам.
    assert turnovers[0] < turnovers[-1]
    assert total_costs[0] < total_costs[-1]
    assert tracking[0] > tracking[-1]
    assert np.all(np.diff(turnovers) >= -1e-9)
    assert np.all(np.diff(total_costs) >= -1e-9)
    assert np.all(np.diff(tracking) <= 1e-9)
