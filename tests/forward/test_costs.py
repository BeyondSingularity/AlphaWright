"""Unit tests for the short-carry fee grid (full T-Invest tariff tables)."""

from __future__ import annotations

import pytest

from backend.forward.costs import short_carry_daily_fee


@pytest.mark.parametrize(
    ("tariff", "notional", "fee"),
    [
        # Free ceiling and the flat-bracket boundaries (``<= upper`` semantics).
        ("investor", 0.0, 0.0),
        ("investor", 5_000.0, 0.0),  # at the free ceiling
        ("investor", 5_000.01, 40.0),  # just over → first flat bracket
        ("investor", 50_000.0, 40.0),
        ("investor", 50_000.01, 80.0),
        ("investor", 500_000.0, 375.0),  # the ~1M-book dollar-neutral case
        ("investor", 1_000_000.0, 750.0),
        ("investor", 10_000_000.0, 7_200.0),  # top flat bracket
        ("trader", 5_000.0, 0.0),
        ("trader", 50_000.0, 40.0),
        ("trader", 100_000.0, 75.0),
        ("trader", 1_000_000.0, 700.0),
        ("trader", 10_000_000.0, 6_900.0),
        ("premium", 50_000.0, 35.0),
        ("premium", 100_000.0, 70.0),
        ("premium", 1_000_000.0, 680.0),
        ("premium", 10_000_000.0, 6_800.0),
    ],
)
def test_flat_brackets(tariff: str, notional: float, fee: float) -> None:
    assert short_carry_daily_fee(notional, tariff) == fee


@pytest.mark.parametrize(
    ("tariff", "notional", "fee"),
    [
        # Percentage-of-notional tiers above 10M ₽ — fee = rate × notional.
        ("investor", 25_000_000.0, 0.00070 * 25_000_000.0),
        ("investor", 50_000_000.0, 0.00067 * 50_000_000.0),
        ("investor", 100_000_000.0, 0.00059 * 100_000_000.0),  # unbounded top tier
        ("trader", 25_000_000.0, 0.00068 * 25_000_000.0),
        ("trader", 50_000_000.0, 0.00065 * 50_000_000.0),
        ("trader", 100_000_000.0, 0.00057 * 100_000_000.0),
        ("premium", 25_000_000.0, 0.00066 * 25_000_000.0),
        ("premium", 50_000_000.0, 0.00063 * 50_000_000.0),
        ("premium", 100_000_000.0, 0.00055 * 100_000_000.0),
    ],
)
def test_percentage_tiers(tariff: str, notional: float, fee: float) -> None:
    assert short_carry_daily_fee(notional, tariff) == pytest.approx(fee)


def test_tariff_is_case_insensitive() -> None:
    assert short_carry_daily_fee(500_000.0, "INVESTOR") == 375.0


def test_unknown_tariff_raises() -> None:
    with pytest.raises(KeyError):
        short_carry_daily_fee(100_000.0, "platinum")
