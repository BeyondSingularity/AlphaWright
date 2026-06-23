"""Публичная точка входа слоя данных.

``MarketDataLoader.load(universe, start, end)`` — основной вызов, которым
пользуются остальные части системы. Метод преобразует заданный набор
инструментов в конкретные инструменты, загружает дневную историю по каждому
из них (по возможности используя кэш) и формирует основной результат слоя:
**выровненные матрицы T×N** для open/high/low/close/volume — с общей осью
времени, общей осью инструментов и NaN в местах пропусков

Выравнивание выполняется по **объединению** торговых дней всех инструментов:
если один инструмент не торговался в день, когда торговался другой, в его
ячейке будет NaN, а строка не будет удалена. Благодаря этому последующее
межинструментальное ранжирование ``rank`` корректно по построению.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from typing import cast

import numpy as np
import pandas as pd
from numpy.typing import NDArray

from backend.data.tinvest.candles import OHLCV_COLUMNS, CandlesClient
from backend.data.tinvest.instruments import InstrumentInfo, InstrumentsClient
from backend.data.universe import resolve_universe


@dataclass
class MarketData:
    """Выровненные дневные данные OHLCV для набора инструментов за период.

    Каждый из массивов ``open``/``high``/``low``/``close``/``volume`` имеет размер
    ``(T, N)`` и тип float: строка *i* соответствует ``timestamps[i]``, а столбец
    *j* — ``tickers[j]`` и ``figis[j]``. Пропуски обозначаются NaN.

    ``sectors``, ``issue_sizes`` и ``lot_sizes`` — справочные данные по инструментам
    длиной N, соответствующие ``tickers``; это не временные ряды. Они содержат
    данные, которых нет в OHLCV: сектор для ``indneutralize``, количество акций
    в обращении для расчёта капитализации и размер лота, необходимый для перевода
    брокерского объёма в лотах в объём в штуках (``volume × lot``). Эти данные
    используются модулем расчёта для самого ``volume`` и для ``adv`` — рублёвого
    оборота ``close × volume × lot``. При необходимости модуль расчёта приводит
    их к размерности T.
    """

    timestamps: pd.DatetimeIndex
    tickers: tuple[str, ...]
    figis: tuple[str, ...]
    sectors: tuple[str, ...]
    issue_sizes: tuple[int, ...]
    lot_sizes: tuple[int, ...]
    open: NDArray[np.float64]
    high: NDArray[np.float64]
    low: NDArray[np.float64]
    close: NDArray[np.float64]
    volume: NDArray[np.float64]

    @property
    def shape(self) -> tuple[int, int]:
        """``(T, N)`` — число торговых дней × число инструментов."""
        return (len(self.timestamps), len(self.tickers))

    def field(self, name: str) -> NDArray[np.float64]:
        """Матрица T×N для одного поля OHLCV, выбранного по имени."""
        if name not in OHLCV_COLUMNS:
            raise KeyError(f"Unknown field {name!r}; expected one of {OHLCV_COLUMNS}.")
        return cast(NDArray[np.float64], getattr(self, name))

    def frame(self, name: str) -> pd.DataFrame:
        """Одно поле в виде DataFrame с подписями строк и столбцов: строки — дни столбцы — тикеры"""
        return pd.DataFrame(self.field(name), index=self.timestamps, columns=list(self.tickers))

    def slice_rows(self, start: int) -> MarketData:
        """Представление данных, начиная со строки ``start``: ось времени и OHLCV
        обрезаются, а справочные данные по инструментам сохраняются без изменений,
        поскольку они не являются временными рядами.

        Используется для удаления строк прогрева после расчёта на расширенном окне
        с добавленной историей. Благодаря этому итоговый backtest/replay покрывает
        ровно запрошенный период, а сигнал внутри него рассчитывается с учётом
        реальной предшествующей истории (см. api/services/decision_data).
        """
        return MarketData(
            timestamps=self.timestamps[start:],
            tickers=self.tickers,
            figis=self.figis,
            sectors=self.sectors,
            issue_sizes=self.issue_sizes,
            lot_sizes=self.lot_sizes,
            open=self.open[start:],
            high=self.high[start:],
            low=self.low[start:],
            close=self.close[start:],
            volume=self.volume[start:],
        )


class MarketDataLoader:
    """Преобразует заданный набор инструментов и выравнивает данные в матрицы T×N.

    Кэшированием управляют клиенты ``InstrumentsClient`` и ``CandlesClient``;
    этот слой только координирует разрешение инструментов и выравнивание данных.
    """

    def __init__(self, instruments: InstrumentsClient, candles: CandlesClient) -> None:
        self._instruments = instruments
        self._candles = candles

    def load(self, universe: str | Sequence[str], start: date, end: date) -> MarketData:
        if start > end:
            raise ValueError(f"start ({start}) must not be after end ({end}).")
        resolved = resolve_universe(universe)
        infos = self._instruments.resolve(resolved.tickers)
        per_figi = {info.figi: self._candles.daily(info.figi, start, end) for info in infos}
        return _align(infos, per_figi)

    def resolve(self, universe: str | Sequence[str]) -> list[InstrumentInfo]:
        """Преобразовать описание набора инструментов в справочные данные по ним,
        не загружая свечи.

        Поток запуска forward-test использует этот метод, чтобы зафиксировать набор
        инструментов в виде конкретных тикеров и проверить доступность коротких
        позиций по каждому из них без загрузки исторических данных.
        """
        return self._instruments.resolve(resolve_universe(universe).tickers)


def _align(infos: list[InstrumentInfo], per_figi: dict[str, pd.DataFrame]) -> MarketData:
    frames = [per_figi[info.figi] for info in infos]

    index = pd.DatetimeIndex([], name="time")
    for frame in frames:
        index = index.union(frame.index)
    index = pd.DatetimeIndex(index, name="time")
    index = index[index.weekday < 5]

    matrices: dict[str, NDArray[np.float64]] = {}
    for column in OHLCV_COLUMNS:
        if frames:
            cols = [per_figi[info.figi][column].reindex(index) for info in infos]
            matrices[column] = np.column_stack([c.to_numpy(dtype="float64") for c in cols])
        else:
            matrices[column] = np.empty((len(index), 0), dtype="float64")

    return MarketData(
        timestamps=index,
        tickers=tuple(info.ticker for info in infos),
        figis=tuple(info.figi for info in infos),
        sectors=tuple(info.sector for info in infos),
        issue_sizes=tuple(info.issue_size for info in infos),
        lot_sizes=tuple(info.lot for info in infos),
        open=matrices["open"],
        high=matrices["high"],
        low=matrices["low"],
        close=matrices["close"],
        volume=matrices["volume"],
    )
