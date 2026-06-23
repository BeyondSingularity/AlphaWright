"""Тесты метрик: каждое итоговое значение проверяется по ручному расчету."""

from __future__ import annotations

import numpy as np

from backend.backtest.metrics import compute_metrics


def test_total_return_compounds() -> None:
    r = np.array([0.01, -0.005, 0.02])
    m = compute_metrics(r, np.zeros((3, 2)), np.zeros(3))
    assert np.isclose(m.total_return, 1.01 * 0.995 * 1.02 - 1.0)


def test_sharpe_matches_manual() -> None:
    r = np.array([0.01, 0.02, -0.01, 0.03, 0.0])
    m = compute_metrics(r, np.zeros((5, 1)), np.zeros(5))
    assert np.isclose(m.sharpe, r.mean() / r.std(ddof=1) * np.sqrt(252))


def test_volatility_is_annualized_sample_std() -> None:
    r = np.array([0.01, 0.02, -0.01, 0.03, 0.0])
    m = compute_metrics(r, np.zeros((5, 1)), np.zeros(5))
    assert np.isclose(m.ann_volatility, r.std(ddof=1) * np.sqrt(252))


def test_constant_returns_give_nan_sharpe() -> None:
    m = compute_metrics(np.zeros(10), np.zeros((10, 1)), np.zeros(10))
    assert np.isnan(m.sharpe)


def test_max_drawdown_on_crafted_curve() -> None:
    # equity 1.1 -> 1.21, пик, затем 0.968: просадка от пика до минимума равна −20%
    m = compute_metrics(np.array([0.1, 0.1, -0.2]), np.zeros((3, 1)), np.zeros(3))
    assert np.isclose(m.max_drawdown, -0.2)


def test_turnover_and_total_cost() -> None:
    trades = np.array([[0.5, -0.5], [0.1, -0.1]])  # turnover 1.0, 0.2 -> среднее 0.6
    m = compute_metrics(np.array([0.0, 0.0]), trades, np.array([0.001, 0.0002]))
    assert np.isclose(m.avg_turnover, 0.6)
    assert np.isclose(m.total_cost, 0.0012)


def test_empty_series_is_safe() -> None:
    m = compute_metrics(np.array([]), np.zeros((0, 2)), np.array([]))
    assert m.total_return == 0.0
    assert np.isnan(m.sharpe)
