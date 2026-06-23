"""Стоимость удержания позиции в replay: плата T-Invest за перенос коротких позиций
по тарифу «Инвестор».

Перенос непокрытой, то есть короткой, позиции через ночь требует ежедневной платы
от совокупной стоимости коротких позиций. Размер платы задается опубликованной
ступенчатой таблицей и начисляется за каждый календарный день удержания позиции,
включая выходные и праздничные дни.

Replay — единственный режим, где эта стоимость рассчитывается явно: бэктест
остается идеализированным, а live отражает фактическое поведение sandbox.
Именно эта плата делает короткую часть рыночно-нейтрального портфеля реалистично
затратной.

Поиск тарифа выполняется по совокупной стоимости коротких позиций, а не отдельно
по каждой позиции. Полная тарифная сетка рассчитана на уровень счета до 50 млн ₽.
Здесь оставлен только диапазон, достижимый в sandbox-масштабе, то есть до 1 млн ₽:
replay запускается примерно с 1 млн ₽ капитала, поэтому короткая часть
рыночно-нейтрального портфеля остается около 0,5 млн ₽ и не достигает более
высоких ступеней или процентных тарифов. Эти недостижимые уровни опущены.

Торговая комиссия учитывается отдельно и использует общие ставки тарифов из
:mod:`backend.execution.costs`.
"""

from __future__ import annotations

import math

_Bracket = tuple[float, float, bool]

_CARRY_TABLES: dict[str, tuple[_Bracket, ...]] = {
    "investor": (
        (5_000, 0.0, False),
        (50_000, 40.0, False),
        (100_000, 80.0, False),
        (250_000, 190.0, False),
        (500_000, 375.0, False),
        (1_000_000, 750.0, False),
        (2_500_000, 1_850.0, False),
        (5_000_000, 3_700.0, False),
        (10_000_000, 7_200.0, False),
        (25_000_000, 0.00070, True),
        (50_000_000, 0.00067, True),
        (math.inf, 0.00059, True),
    ),
    "trader": (
        (5_000, 0.0, False),
        (50_000, 40.0, False),
        (100_000, 75.0, False),
        (250_000, 180.0, False),
        (500_000, 350.0, False),
        (1_000_000, 700.0, False),
        (2_500_000, 1_750.0, False),
        (5_000_000, 3_500.0, False),
        (10_000_000, 6_900.0, False),
        (25_000_000, 0.00068, True),
        (50_000_000, 0.00065, True),
        (math.inf, 0.00057, True),
    ),
    "premium": (
        (5_000, 0.0, False),
        (50_000, 35.0, False),
        (100_000, 70.0, False),
        (250_000, 175.0, False),
        (500_000, 340.0, False),
        (1_000_000, 680.0, False),
        (2_500_000, 1_700.0, False),
        (5_000_000, 3_400.0, False),
        (10_000_000, 6_800.0, False),
        (25_000_000, 0.00066, True),
        (50_000_000, 0.00063, True),
        (math.inf, 0.00055, True),
    ),
}


def short_carry_daily_fee(short_notional: float, tariff: str) -> float:
    """Daily carry fee for an aggregate short of ``short_notional`` ₽ on ``tariff``.

    ``tariff`` is a plan name (``investor`` / ``trader`` / ``premium``, case-insensitive)
    — the same plan that sets the trade commission. Multiply the result by the number of
    calendar days held to the next rebalance for the period's carry.
    """
    try:
        table = _CARRY_TABLES[tariff.lower()]
    except KeyError as exc:
        raise KeyError(
            f"unknown tariff {tariff!r}; expected one of {sorted(_CARRY_TABLES)}"
        ) from exc

    for upper, amount, is_pct in table:
        if short_notional <= upper:
            return amount * short_notional if is_pct else amount
    raise AssertionError("unreachable: the top carry bracket is unbounded")  # pragma: no cover
