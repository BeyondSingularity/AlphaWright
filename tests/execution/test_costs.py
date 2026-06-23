"""
Издержки: тарифные пресеты, пропорциональная комиссия и проскальзывание,
а также корневой market impact.
"""

from __future__ import annotations

import numpy as np
import pytest

from backend.execution.costs import (
    TARIFFS,
    CostContext,
    ProportionalCost,
    SqrtImpactCost,
    tariff_rate,
)


def test_three_tariff_presets() -> None:
    assert set(TARIFFS) == {"investor", "trader", "premium"}
    assert tariff_rate("Investor") == 0.003  # без учета регистра
    assert tariff_rate("trader") == 0.0005
    assert tariff_rate("premium") == 0.0004


def test_unknown_tariff_raises() -> None:
    with pytest.raises(KeyError):
        tariff_rate("vip")


def test_proportional_cost_is_rate_times_turnover() -> None:
    trades = np.array([[0.5, -0.5], [0.1, -0.1]])  # дневной turnover 1.0 и 0.2
    ctx = CostContext(capital=1_000_000.0, adv_notional=np.ones_like(trades))
    cost = ProportionalCost(fee_rate=0.001).cost(trades, ctx)
    np.testing.assert_allclose(cost, [0.001, 0.0002])


def test_proportional_slippage_adds_to_rate() -> None:
    trades = np.array([[0.5, -0.5]])
    ctx = CostContext(capital=1.0, adv_notional=np.ones_like(trades))
    base = ProportionalCost(fee_rate=0.001).cost(trades, ctx)
    slipped = ProportionalCost(0.001, slippage_rate=0.0005).cost(trades, ctx)
    np.testing.assert_allclose(slipped, base * 1.5)


def test_from_tariff_uses_the_preset_rate() -> None:
    model = ProportionalCost.from_tariff("trader")
    assert model.fee_rate == 0.0005


def test_zero_trades_zero_cost() -> None:
    trades = np.zeros((3, 4))
    ctx = CostContext(capital=1e6, adv_notional=np.ones((3, 4)))
    for model in (ProportionalCost(0.003), SqrtImpactCost(0.003, impact_coef=0.1)):
        np.testing.assert_array_equal(model.cost(trades, ctx), np.zeros(3))


def test_sqrt_impact_is_superlinear_in_trade_size() -> None:
    # Масштабирование |Δw|^1.5: удвоение сделки увеличивает impact более чем в 2 раза.
    model = SqrtImpactCost(fee_rate=0.0, impact_coef=0.1)
    ctx = CostContext(capital=1e6, adv_notional=np.full((1, 1), 1e6))
    small = model.cost(np.array([[0.01]]), ctx)[0]
    big = model.cost(np.array([[0.02]]), ctx)[0]
    assert big > 2 * small


def test_sqrt_impact_falls_with_more_liquidity() -> None:
    model = SqrtImpactCost(fee_rate=0.0, impact_coef=0.1)
    trades = np.array([[0.02]])
    thin = model.cost(trades, CostContext(1e6, np.full((1, 1), 1e5)))[0]
    deep = model.cost(trades, CostContext(1e6, np.full((1, 1), 1e7)))[0]
    assert deep < thin
