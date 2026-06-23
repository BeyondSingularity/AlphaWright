"""Загрузка рыночных данных и вычисление сигнала строго на запрошенном интервале.

Этот код используется как в backtest, так и в replay, чтобы логика подготовки
данных в этих режимах не расходилась. Основная задача — получить сигнал,
корректный уже с первого дня возвращаемого периода. Оконные формулы
(``delta(close, 5)``, ``stddev(close, 20)`` и т. п.) дают NaN на начальных
строках, пока не накоплена необходимая история. Если загружать данные сразу
с даты ``start``, эти строки с NaN попадут внутрь анализируемого интервала.

Поэтому, если формуле требуется история
(:func:`~backend.evaluator.lookback.max_lookback`), загружается расширенный
интервал с достаточно ранней начальной датой. Затем формула вычисляется на всем
этом интервале, после чего и данные, и сигнал обрезаются обратно до ``[start, end]``.
В результате сигнал в первый отображаемый день уже рассчитан по реальной предыдущей
истории. При этом портфель все равно начинает работу с денежных средств именно
в этот день: предварительный разгон на скрытых строках прогрева не выполняется,
поскольку он исказил бы фактическую точку входа. Если формуле не нужна история,
данные сразу загружаются на интервале ``[start, end]`` без изменений.
"""

from __future__ import annotations

from datetime import date, timedelta

import pandas as pd

from backend.data.market_data import MarketData, MarketDataLoader
from backend.dsl.ast_nodes import Expr
from backend.evaluator import evaluate
from backend.evaluator.lookback import max_lookback, warmup_calendar_days
from backend.plugins import PluginRegistry
from backend.types import Field


def evaluate_windowed(
    loader: MarketDataLoader,
    ast: Expr,
    universe: str | list[str],
    start: date,
    end: date,
    registry: PluginRegistry | None = None,
) -> tuple[MarketData, Field]:
    """Возвращает ``(md, signal)`` на интервале ``[start, end]``; сигнал корректен с первой строки.

    ``ast`` уже скомпилирован вызывающим кодом с учетом доступных плагинов.
    ``registry`` предоставляет плагинные операторы и источники данных для вычисления.
    """
    lookback = max_lookback(ast)
    if lookback == 0:
        md = loader.load(universe, start, end)
        return md, evaluate(ast, md, registry)

    extended_start = start - timedelta(days=warmup_calendar_days(lookback))
    md_ext = loader.load(universe, extended_start, end)
    signal_ext = evaluate(ast, md_ext, registry)
    cut = int(md_ext.timestamps.searchsorted(pd.Timestamp(start)))
    return md_ext.slice_rows(cut), signal_ext[cut:]
