"""Метрики backtest: сжатое представление equity curve в показателях для анализа.

Все метрики рассчитываются внутри проекта без использования quantstats. Набор
показателей небольшой, и каждая метрика реализуется явно в несколько строк, что
проще обосновать в ВКР, чем внутреннюю логику сторонней библиотеки. Каждая метрика
соответствует одному из ключевых вопросов исследования: принесла ли стратегия
доход, при каком уровне риска и с какими торговыми издержками. Поэтому набор
намеренно ограничен. Например, win-rate не включен, поскольку он хуже отражает
качество стратегии, чем уже выбранные показатели.

Доходности задаются как **дневные net returns** в долях капитала: P&L удерживаемых
позиций за вычетом издержек. Годовое приведение использует ``periods_per_year``
торговых дней: стандартно 252, что достаточно близко для MOEX.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from backend.types import Field

#: Количество торговых дней в году для годового приведения доходности, волатильности и Sharpe.
PERIODS_PER_YEAR = 252


@dataclass(frozen=True)
class Metrics:
    """Итоговые показатели одного backtest.

    - ``total_return`` — совокупная net return за весь период с учетом сложного процента
      (например, ``0.18`` соответствует +18%).
    - ``ann_return`` — та же доходность, приведенная к году геометрическим способом.
    - ``ann_volatility`` — годовая стандартная волатильность дневных доходностей,
      то есть показатель риска.
    - ``sharpe`` — годовое отношение среднего значения к σ для дневных доходностей:
      доходность на единицу риска. Для долларово-нейтрального портфеля ``rf = 0``.
      Если доходности не меняются, значение равно ``nan``.
    - ``max_drawdown`` — наибольшее снижение equity curve от локального максимума
      до последующего минимума; значение не больше 0.
    - ``avg_turnover`` — средний дневной ``Σ |trade|`` в единицах веса, то есть
      интенсивность торговли.
    - ``total_cost`` — суммарные торговые издержки за период в долях капитала.
    """

    total_return: float
    ann_return: float
    ann_volatility: float
    sharpe: float
    max_drawdown: float
    avg_turnover: float
    total_cost: float


def compute_metrics(
    net_returns: NDArray[np.float64],
    trades: Field,
    costs: NDArray[np.float64],
    *,
    periods_per_year: int = PERIODS_PER_YEAR,
) -> Metrics:
    """Рассчитывает :class:`Metrics` по дневным net returns, сделкам и издержкам."""
    r = np.asarray(net_returns, dtype=np.float64)
    n = r.size
    if n == 0:
        nan = float("nan")
        return Metrics(0.0, 0.0, 0.0, nan, 0.0, 0.0, 0.0)

    equity = np.cumprod(1.0 + r)
    total_return = float(equity[-1] - 1.0)
    # Если equity стала ≤ 0, годовая доходность теряет экономический смысл;
    # ограничиваем ее значением −100%.
    ann_return = float(equity[-1] ** (periods_per_year / n) - 1.0) if equity[-1] > 0.0 else -1.0

    vol = float(np.std(r, ddof=1)) if n > 1 else 0.0
    ann_volatility = vol * np.sqrt(periods_per_year)
    sharpe = float(np.mean(r)) / vol * np.sqrt(periods_per_year) if vol > 0.0 else float("nan")

    running_max = np.maximum.accumulate(equity)
    drawdown = equity / running_max - 1.0
    max_drawdown = float(drawdown.min())

    turnover = np.nansum(np.abs(trades), axis=1)
    avg_turnover = float(np.mean(turnover)) if turnover.size else 0.0
    total_cost = float(np.nansum(costs))

    return Metrics(
        total_return=total_return,
        ann_return=ann_return,
        ann_volatility=ann_volatility,
        sharpe=sharpe,
        max_drawdown=max_drawdown,
        avg_turnover=avg_turnover,
        total_cost=total_cost,
    )
