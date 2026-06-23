"""Backtest engine: signal + market data + config → стратегия с рассчитанными метриками.

Этот модуль координирует работу слоев Phase 4 во времени. На вход поступает
``(T, N)`` **signal**, уже вычисленный заранее: engine ничего не знает о DSL,
что сохраняет четкую границу между вычислением формулы и backtest. Далее
выполняется цепочка:

    signal ──▶ construction (целевые веса) ──▶ rebalance (α blend → удерживаемые веса, trades)
                                                                                   │
    equity curve ◀── накопление net returns ◀── holding P&L − costs ◀────────────┘

**Учет ведется через веса портфеля** — это стандартный подход для оценки alpha-
сигналов. Так оцениваются формулы у Kakushadze и в исследованиях факторных
стратегий в целом: портфель хранит веса, получает доходность ``Σ w · return``
и платит издержки по ``Σ |Δw|``. Полноценная модель позиций и денежных остатков
добавила бы реализма, который трудно откалибровать на дневных данных, и при этом
вернула бы шум, мешающий оценке качества сигнала: целые лоты, неинвестированный
остаток денежных средств и другие технические эффекты.

**Временная логика: один день, close-to-close, без look-ahead.** Веса, удерживаемые
на день ``t``, определены по данным до дня ``t-1`` включительно. Они получают
доходность дня ``t``: ``close[t]/close[t-1] - 1``. Сигнал никогда не получает
ту доходность, на основе которой он был сформирован. Технически это выражается
как ``new[t-1]`` × ``return[t]``. Внутридневного времени здесь нет: один дневной
bar соответствует одному шагу принятия решения. Реальное время выставления заявок
относится к live forward-test (Phase 8).

Возвращаемый :class:`BacktestResult` хранит в памяти **полную дневную историю**
backtest: веса, сделки, издержки, доходности и equity. Эти данные используются
для последующей визуализации и не записываются на диск или в базу данных
на этом уровне (Phase 5).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from numpy.typing import NDArray

from backend.backtest.metrics import Metrics, compute_metrics
from backend.data.market_data import MarketData
from backend.evaluator.operators import trailing_mean
from backend.execution.costs import CostContext, CostModel, ProportionalCost
from backend.execution.rebalance import rebalance
from backend.portfolio.construction import target_weights
from backend.types import Field


def _default_cost_model() -> CostModel:
    # Тариф Investor 0.3% — реалистичный тариф для целевой аудитории проекта
    # и консервативное значение по умолчанию с наибольшей комиссией.
    # При необходимости переопределяется через BacktestConfig.cost_model.
    return ProportionalCost.from_tariff("investor")


@dataclass(frozen=True)
class BacktestConfig:
    """Параметры одного backtest.

    - ``capital`` — начальный капитал в рублях; задает масштаб equity и масштаб impact.
    - ``aggressiveness`` — параметр ребалансировки ``α ∈ [0, 1]``:
      1 означает полную ребалансировку каждый день.
    - ``cap`` — ограничение абсолютного веса одного инструмента
      (``None`` означает отсутствие ограничения). Значение по умолчанию 0.10
      примерно в 3 раза больше естественного веса ~1/N для universe top-30,
      поэтому ограничение срабатывает только для действительно концентрированной alpha.
    - ``cost_model`` — модель торговых издержек; по умолчанию пропорциональная
      модель с тарифом Investor.
    - ``adv_window`` — trailing window в днях для average daily turnover,
      который используется impact-моделью издержек; для пропорциональной модели
      этот параметр не влияет на результат.
    """

    capital: float = 1_000_000.0
    aggressiveness: float = 1.0
    cap: float | None = 0.10
    cost_model: CostModel = field(default_factory=_default_cost_model)
    adv_window: int = 20


@dataclass(frozen=True)
class BacktestResult:
    """Полная запись одного backtest, хранящаяся в памяти для анализа и визуализации.

    Дневные ряды выровнены по ``timestamps`` и имеют длину T; ось инструментов
    выровнена по ``tickers`` и имеет длину N.
    """

    timestamps: pd.DatetimeIndex
    tickers: tuple[str, ...]
    weights: Field  # (T, N) — веса портфеля после ребалансировки каждого дня
    trades: Field  # (T, N) — изменение весов, проторгованное в каждый день
    gross_returns: NDArray[np.float64]  # (T,) — P&L удерживаемых позиций, доля капитала
    costs: NDArray[np.float64]  # (T,) — торговые издержки, доля капитала
    net_returns: NDArray[np.float64]  # (T,) — gross_returns − costs
    equity: NDArray[np.float64]  # (T,) — стоимость портфеля во времени: capital · Π(1+net)
    metrics: Metrics


def run_backtest(
    signal: Field, md: MarketData, config: BacktestConfig | None = None
) -> BacktestResult:
    """Выполняет один backtest для ``signal`` на данных ``md`` с заданной ``config``."""
    config = config or BacktestConfig()
    t_len = md.shape[0]

    targets = target_weights(signal, cap=config.cap)
    new, trades = rebalance(targets, config.aggressiveness)

    returns = np.full_like(md.close, np.nan)
    with np.errstate(divide="ignore", invalid="ignore"):
        returns[1:] = md.close[1:] / md.close[:-1] - 1.0

    gross = np.zeros(t_len, dtype=np.float64)
    if t_len > 1:
        gross[1:] = np.nansum(new[:-1] * returns[1:], axis=1)

    adv_notional = trailing_mean(_turnover(md), config.adv_window)
    ctx = CostContext(capital=config.capital, adv_notional=adv_notional)
    costs = config.cost_model.cost(trades, ctx)
    net = gross - costs
    equity = np.asarray(config.capital * np.cumprod(1.0 + net), dtype=np.float64)

    held_any = np.flatnonzero(np.any(new != 0.0, axis=1))
    start = int(held_any[0]) if held_any.size else t_len
    metrics = compute_metrics(net[start:], trades[start:], costs[start:])

    return BacktestResult(
        timestamps=md.timestamps,
        tickers=md.tickers,
        weights=new,
        trades=trades,
        gross_returns=gross,
        costs=costs,
        net_returns=net,
        equity=equity,
        metrics=metrics,
    )


def _turnover(md: MarketData) -> Field:
    """Daily ruble turnover ``close × volume_shares`` (volume is lots → × lot)."""
    lot = np.asarray(md.lot_sizes, dtype=np.float64)[np.newaxis, :]
    return md.close * md.volume * lot
