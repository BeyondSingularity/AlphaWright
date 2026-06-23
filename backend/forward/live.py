"""Шаг live forward-test: дневная ребалансировка через sandbox.

Запускается один раз в торговый день в 10:05 cron-процессом. Использует то же
дискретное решение, что и replay; отличаются только источник текущих позиций и
место отправки заявок. Текущие позиции берутся из реального счета sandbox, а
заявки выставляются как реальные рыночные заявки sandbox и исполняются по текущей
рыночной цене.

Сам шаг является чистой функцией от формулы, набора инструментов, параметров и
переданных клиентов брокера. В нем нет работы с базой данных и планировщиком,
поэтому его можно тестировать на синтетическом загрузчике данных и фиктивном
sandbox-клиенте. Внешний runner добавляет проверку торгового дня и запись в БД.

Самовосстановление: шаг читает фактические позиции на счете и торгует только
разницу до целевого портфеля. Если процесс завершается с ошибкой в середине шага,
``last_execution_date`` не обновляется. Следующий запуск заново считывает уже
частично измененный счет и закрывает оставшееся расхождение, возвращаясь к цели
без повторного исполнения тех же сделок. Если отдельная заявка отклонена, например
из-за невозможности открыть короткую позицию или нехватки средств, это записывается
в журнал, а заявка пропускается. Разница на следующий день учтет это отклонение.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date, timedelta

import numpy as np

from backend.data.market_data import MarketDataLoader
from backend.data.tinvest.sandbox import SandboxClient
from backend.dsl import compile_formula
from backend.evaluator import evaluate
from backend.evaluator.lookback import max_lookback, warmup_calendar_days
from backend.forward.step import compute_orders
from backend.plugins import PluginRegistry
from backend.portfolio.construction import target_weights

try:  # ошибка брокера из SDK; импорт остается безопасным для окружений без SDK
    from t_tech.invest import RequestError
except ImportError:  # pragma: no cover
    RequestError = Exception  # type: ignore[assignment, misc]

logger = logging.getLogger(__name__)

#: Минимальная глубина загрузки данных, независимо от окна в формуле. Этого хватает,
#: чтобы диапазон всегда содержал последний торговый день даже после длинного перерыва
#: вроде январских праздников примерно на 8 дней, с учетом соседних выходных.
#: Шаг live использует только последнюю строку сигнала, поэтому пустая загрузка была бы
#: критичной ошибкой; этот запас предотвращает такую ситуацию.

_MIN_LOAD_DAYS = 14


@dataclass(frozen=True)
class StepSnapshot:
    """Результат одного шага live для строки истории forward-test."""

    portfolio_value: float
    positions: dict[str, dict[str, float]]  # тикер -> {"lots", "value"} после выполнения шага
    orders: dict[str, int]  # тикер -> число лотов, проторгованных на этом шаге, со знаком


def execute_forward_step(
    formula: str,
    universe: str | list[str],
    *,
    loader: MarketDataLoader,
    sandbox: SandboxClient,
    account_id: str,
    today: date,
    aggressiveness: float,
    cap: float | None,
    registry: PluginRegistry | None = None,
) -> StepSnapshot:
    """Рассчитать и выполнить сегодняшнюю ребалансировку через sandbox; вернуть снимок результата"""
    ast = compile_formula(formula, registry) if registry else compile_formula(formula)
    # Загружаем ровно такой исторический диапазон, какой нужен окнам формулы,
    # плюс минимальный запас, а не фиксированную заведомо большую глубину.
    # Это тот же статический lookback, который используется в backtest и replay.
    # В дальнейшем берется только последняя строка сигнала.
    load_days = max(warmup_calendar_days(max_lookback(ast)), _MIN_LOAD_DAYS)
    md = loader.load(universe, today - timedelta(days=load_days + 1), today - timedelta(days=1))
    signal = evaluate(ast, md, registry)
    target_row = target_weights(signal, cap=cap)[-1]
    sizing_prices = md.close[-1]  # вчерашнее закрытие; заявки все равно исполняются по рынку
    lot_sizes = np.asarray(md.lot_sizes, dtype=np.int64)

    portfolio = sandbox.portfolio(account_id)
    current_lots = np.array(
        [
            int(portfolio.positions[figi].lots) if figi in portfolio.positions else 0
            for figi in md.figis
        ],
        dtype=np.int64,
    )
    orders = compute_orders(
        target_row, current_lots, sizing_prices, lot_sizes, portfolio.total_value, aggressiveness
    )

    figi_to_ticker = dict(zip(md.figis, md.tickers, strict=True))
    placed = [(figi, int(lots)) for figi, lots in zip(md.figis, orders, strict=True) if lots != 0]
    # Сначала продажи, то есть отрицательные заявки, чтобы освободить деньги перед покупками.
    for figi, lots in sorted(placed, key=lambda pair: pair[1]):
        try:
            sandbox.place_market_order(account_id, figi, lots)
        except RequestError as exc:
            logger.warning("forward order rejected for %s (%+d lots): %s", figi, lots, exc)

    final = sandbox.portfolio(account_id)
    return StepSnapshot(
        portfolio_value=final.total_value,
        positions={
            figi_to_ticker[figi]: {"lots": int(holding.lots), "value": holding.value}
            for figi, holding in final.positions.items()
            if figi in figi_to_ticker
        },
        orders={figi_to_ticker[figi]: lots for figi, lots in placed},
    )
