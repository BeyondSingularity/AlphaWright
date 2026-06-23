"""Replay: запуск логики live-решения и исполнения на реальном историческом периоде.

Replay занимает промежуточное место по реалистичности между backtest и live
(backtest < replay < live). Он использует тот же дискретный шаг, что и live,
но проходит по историческим торговым дням в ускоренном режиме и исполняет сделки
по реальной архивной цене на 10:05 через внутреннюю книгу учета
(:class:`~backend.forward.book.Book`), а не через брокера.

Такой режим учитывает то, что идеализированный бэктест на весах портфеля
не моделирует напрямую: округление до целых лотов, реальный денежный остаток,
комиссию по каждой сделке и ежедневную плату за перенос коротких позиций.
При этом replay остается детерминированным и работает без подключения к брокеру.

Задержка исполнения на один день, используемая в бэктесте, здесь задана явно:
сигнал, рассчитанный по данным до закрытия дня *t−1*, исполняется в 10:05 дня *t*.
Удерживаемые позиции каждый день оцениваются по цене на 10:05 этого дня; если по
инструменту в этот момент нет сделки, используется последняя известная цена.
Поэтому кривая капитала является честной переоценкой по рынку для портфеля,
торгуемого дискретными лотами.

``run_replay`` принимает уже рассчитанный **signal**: DSL и evaluator остаются
снаружи, как и в бэктесте. Также передаются ежедневные данные для принятия решений
и выровненная матрица цен на 10:05; внешняя оркестрация подготавливает эти данные.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from numpy.typing import NDArray

from backend.backtest.metrics import Metrics, compute_metrics
from backend.data.market_data import MarketData
from backend.execution.costs import tariff_rate
from backend.forward.book import Book
from backend.forward.costs import short_carry_daily_fee
from backend.forward.step import compute_orders
from backend.portfolio.construction import target_weights
from backend.types import Field


@dataclass(frozen=True)
class ReplayConfig:
    """Параметры одного запуска replay.

    Значения по умолчанию соответствуют настройкам бэктеста и масштабу sandbox.

    - ``capital`` — начальный капитал в рублях; примерно 1 млн ₽
    - ``aggressiveness`` — коэффициент ребалансировки ``α ∈ [0, 1]``;
    - ``cap`` — ограничение абсолютного веса одного инструмента (``None`` — без ограничения).
    - ``tariff`` — тариф для расчета комиссии (``investor`` / ``trader`` / ``premium``).
    """

    capital: float = 1_000_000.0
    aggressiveness: float = 1.0
    cap: float | None = 0.10
    tariff: str = "investor"


@dataclass(frozen=True)
class ReplayResult:
    """Полная запись одного запуска replay, хранящаяся в памяти для анализа и визуализации.

    Дневные ряды выровнены по ``timestamps`` длины T, а ось инструментов — по
    ``tickers`` длины N. ``lots`` содержит позиции в лотах после каждого дня,
    а ``trades`` — заявки в целых лотах, выставленные в этот день.
    """

    timestamps: pd.DatetimeIndex
    tickers: tuple[str, ...]
    equity: NDArray[np.float64]  # (T,) стоимость книги учета по ценам 10:05 каждого дня
    net_returns: NDArray[np.float64]  # (T,) дневная чистая доходность
    costs: NDArray[np.float64]  # (T,) комиссия и перенос коротких позиций как доля стоимости книги
    lots: NDArray[np.int64]  # (T, N) позиции в лотах после каждого дня
    trades: NDArray[np.int64]  # (T, N) заявки в лотах, выставленные каждый день
    values: NDArray[np.float64]  # (T, N) рыночная стоимость каждой позиции со знаком
    cash: NDArray[np.float64]  # (T,) денежный остаток за день: equity = cash + Σ values
    metrics: Metrics


def run_replay(
    signal: Field,
    md: MarketData,
    exec_prices: NDArray[np.float64],
    config: ReplayConfig | None = None,
) -> ReplayResult:
    """Прогнать ``signal`` на периоде из ``md`` с исполнением по ценам 10:05
    из ``exec_prices``.

    ``exec_prices`` — матрица ``(T, N)`` с ценами открытия на 10:05, выровненная по
    ``md.timestamps`` × ``md.tickers``. Если по инструменту в этот момент не было
    сделки, в матрице стоит NaN. Исполнение использует эти исходные цены, поэтому
    инструмент без цены в конкретный день недоступен для торговли. Для оценки
    портфеля используется копия с заполнением пропусков предыдущими значениями,
    чтобы удерживаемая позиция всегда оценивалась по последней известной цене.
    """
    config = config or ReplayConfig()
    timestamps = md.timestamps
    tickers = md.tickers
    n_days = len(timestamps)
    n_names = len(tickers)
    lot_sizes = np.asarray(md.lot_sizes, dtype=np.int64)
    fee_rate = tariff_rate(config.tariff)

    targets = target_weights(signal, cap=config.cap)
    fills = np.asarray(exec_prices, dtype=np.float64)
    marks = pd.DataFrame(fills).ffill().to_numpy()

    book = Book.empty(config.capital, lot_sizes)
    equity = np.zeros(n_days, dtype=np.float64)
    cash = np.zeros(n_days, dtype=np.float64)
    costs = np.zeros(n_days, dtype=np.float64)
    lots_hist = np.zeros((n_days, n_names), dtype=np.int64)
    trades_hist = np.zeros((n_days, n_names), dtype=np.int64)
    trades_weight: Field = np.zeros((n_days, n_names), dtype=np.float64)

    prev_date: pd.Timestamp | None = None
    prev_short = 0.0
    for i in range(n_days):
        carry = 0.0
        if prev_date is not None:
            held_days = (timestamps[i] - prev_date).days
            carry = short_carry_daily_fee(prev_short, config.tariff) * held_days
            book.charge(carry)

        total_value = book.value(marks[i])
        commission = 0.0
        if i > 0 and total_value > 0.0:
            orders = compute_orders(
                targets[i - 1], book.lots, fills[i], lot_sizes, total_value, config.aggressiveness
            )
            commission = book.apply_fills(orders, fills[i], fee_rate)
            trades_hist[i] = orders
            traded_value = np.abs(orders * lot_sizes * np.nan_to_num(fills[i]))
            trades_weight[i] = traded_value / total_value

        lots_hist[i] = book.lots
        equity[i] = book.value(marks[i])
        cash[i] = book.cash
        costs[i] = (commission + carry) / total_value if total_value > 0.0 else 0.0
        prev_date = timestamps[i]
        prev_short = book.short_notional(marks[i])

    # Рыночная стоимость по каждому инструменту со знаком: короткие позиции отрицательные.
    # Это тот же расчет lots × lot × mark, который Book использует для оценки позиций,
    # поэтому равенство equity == cash + Σ values выполняется точно.
    # Ячейки без позиции или без цены превращаются в 0 через nan_to_num,
    # как и в Book._position_value.
    values = lots_hist * lot_sizes[np.newaxis, :] * np.nan_to_num(marks)

    net_returns = np.zeros(n_days, dtype=np.float64)
    with np.errstate(divide="ignore", invalid="ignore"):
        net_returns[1:] = equity[1:] / equity[:-1] - 1.0
    # Метрики считаются только на активном участке, начиная с первого дня исполнения.
    # Поэтому полностью денежный день 0 не размывает результат, как и в движке бэктеста.
    metrics = compute_metrics(net_returns[1:], trades_weight[1:], costs[1:])

    return ReplayResult(
        timestamps=timestamps,
        tickers=tickers,
        equity=equity,
        net_returns=net_returns,
        costs=costs,
        lots=lots_hist,
        trades=trades_hist,
        values=values,
        cash=cash,
        metrics=metrics,
    )
