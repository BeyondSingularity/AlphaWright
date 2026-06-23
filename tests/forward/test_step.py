"""Unit-тесты общего шага ребалансировки с расчетом по лотам."""

from __future__ import annotations

import numpy as np

from backend.forward.step import compute_orders

_PRICES = np.array([100.0, 200.0])
_LOTS = np.array([1, 1], dtype=np.int64)
_FLAT = np.array([0, 0], dtype=np.int64)
_VALUE = 1_000_000.0


def test_full_aggressiveness_from_flat_hits_target_lots() -> None:
    # целевой вес ±0.5 на книге 1 млн -> номинал ±500 тыс. -> 5000 / -2500 акций при лоте 1.
    orders = compute_orders(np.array([0.5, -0.5]), _FLAT, _PRICES, _LOTS, _VALUE, alpha=1.0)
    assert orders.tolist() == [5000, -2500]


def test_partial_aggressiveness_closes_only_part_of_the_gap() -> None:
    orders = compute_orders(np.array([0.5, -0.5]), _FLAT, _PRICES, _LOTS, _VALUE, alpha=0.5)
    assert orders.tolist() == [2500, -1250]


def test_already_on_target_trades_nothing() -> None:
    held = np.array([5000, -2500], dtype=np.int64)
    orders = compute_orders(np.array([0.5, -0.5]), held, _PRICES, _LOTS, _VALUE, alpha=1.0)
    assert orders.tolist() == [0, 0]


def test_untradeable_price_is_left_untouched() -> None:
    held = np.array([10, 0], dtype=np.int64)
    prices = np.array([np.nan, 200.0])  # у первого инструмента нет цены на этом шаге
    orders = compute_orders(np.array([0.5, -0.5]), held, prices, _LOTS, _VALUE, alpha=1.0)
    assert orders[0] == 0  # инструмент недоступен для торговли -> заявки нет, позиция удерживается
    assert orders[1] == -2500


def test_lot_rounding_snaps_to_whole_lots() -> None:
    # Маленький целевой вес при большом размере лота округляется до нуля лотов: эффект дискретности.
    orders = compute_orders(
        np.array([1e-5, -1e-5]), _FLAT, _PRICES, np.array([1000, 1000], dtype=np.int64), _VALUE, 1.0
    )
    assert orders.tolist() == [0, 0]


def test_nan_target_is_treated_as_flat() -> None:
    held = np.array([5000, 0], dtype=np.int64)
    orders = compute_orders(np.array([np.nan, 0.0]), held, _PRICES, _LOTS, _VALUE, alpha=1.0)
    assert orders[0] == -5000  # целевой вес NaN -> стремимся к нулю -> продаем всю позицию
