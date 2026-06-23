"""Ребалансировка: степень движения к целевым весам и возникающие сделки."""

from __future__ import annotations

import numpy as np

from backend.execution.rebalance import rebalance


def test_alpha_one_jumps_to_target_each_day() -> None:
    targets = np.array([[0.5, -0.5], [-0.3, 0.3], [0.1, -0.1]])
    new, trades = rebalance(targets, 1.0)
    np.testing.assert_allclose(new, targets)
    np.testing.assert_allclose(trades[0], targets[0])  # начальный вход из денежных средств
    np.testing.assert_allclose(trades[1], targets[1] - targets[0])


def test_alpha_zero_never_trades() -> None:
    targets = np.array([[0.5, -0.5], [-0.3, 0.3]])
    new, trades = rebalance(targets, 0.0)
    np.testing.assert_array_equal(new, np.zeros_like(targets))
    np.testing.assert_array_equal(trades, np.zeros_like(targets))


def test_alpha_half_is_exponential_smoothing() -> None:
    new, _ = rebalance(np.array([[1.0], [1.0], [1.0]]), 0.5)
    # удерживаемый вес каждый день закрывает половину разрыва: 0.5, 0.75, 0.875
    np.testing.assert_allclose(new.ravel(), [0.5, 0.75, 0.875])


def test_trades_are_day_to_day_weight_changes() -> None:
    targets = np.array([[0.4, -0.4], [0.2, -0.2], [-0.1, 0.1]])
    new, trades = rebalance(targets, 0.3)
    expected = np.diff(new, axis=0, prepend=np.zeros((1, 2)))
    np.testing.assert_allclose(trades, expected)


def test_lower_alpha_lowers_turnover() -> None:
    targets = np.random.default_rng(0).normal(size=(50, 5))
    low = float(np.abs(rebalance(targets, 0.2)[1]).sum())
    high = float(np.abs(rebalance(targets, 1.0)[1]).sum())
    assert low < high
