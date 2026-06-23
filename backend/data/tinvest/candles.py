"""Дневные данные OHLCV по одному инструменту с использованием кэша.

Метод ``daily()`` возвращает дневные данные OHLCV для одного инструмента в виде
DataFrame, индексированного по торговым дням MOEX. Если запрошенный интервал уже
есть в кэше, данные читаются с диска. Если данных недостаточно, из API
загружается единый непрерывный диапазон, который включает и новый запрос, и ранее
сохраненные данные. После этого кэш обновляется целиком, чтобы сохраненный
интервал оставался непрерывным и без пропусков. Низкоуровневое получение данных
из API находится в закрытом методе :meth:`CandlesClient._fetch_daily`; он не
занимается кэшированием и используется в модульных тестах. Выравнивание данных
по нескольким инструментам в матрицы T×N выполняется уровнем выше, в
:mod:`backend.data.market_data`.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

import pandas as pd
from t_tech.invest.grpc.marketdata import CandleInterval

from backend.data.cache import DataCache
from backend.data.tinvest._common import MSK, latest_complete_date, to_float
from backend.data.tinvest.client import TinvestClient

#: Порядок колонок в OHLCV-таблице; индексом является timestamp торгового дня.
OHLCV_COLUMNS = ("open", "high", "low", "close", "volume")


def _trading_day(moment: datetime) -> pd.Timestamp:
    """Преобразует UTC-время свечи в метку торгового дня MOEX.

    Возвращается Timestamp на полночь без timezone. Благодаря этому свечи разных
    инструментов за один и тот же торговый день получают одинаковую метку индекса
    и точно выравниваются между собой.
    """
    return pd.Timestamp(moment).tz_convert(MSK).normalize().tz_localize(None)


class CandlesClient:
    """Дневные OHLCV-свечи для одного FIGI с чтением из кэша при возможности."""

    def __init__(self, client: TinvestClient, *, cache: DataCache | None = None) -> None:
        self._client = client
        self._cache = cache

    def daily(self, figi: str, start: date, end: date) -> pd.DataFrame:
        """Возвращает дневные OHLCV-данные для ``figi`` на интервале ``[start, end]`` включительно.

        Если кэш уже покрывает нужный интервал, данные берутся с диска и обрезаются
        до запрошенного диапазона. Если кэш не покрывает запрос, загружается весь
        диапазон, включающий и новый запрос, и уже сохраненное покрытие. Полученный
        расширенный набор заменяет данные в кэше. Так кэш всегда хранит один
        **непрерывный** интервал, а не расширенный диапазон с пропуском внутри:
        иначе более поздний запрос в область такого пропуска ошибочно считался бы
        найденным в кэше.
        """
        cached = self._cache.get_candles(figi) if self._cache is not None else None
        if cached is not None and cached.covered_start <= start and cached.covered_end >= end:
            return _slice(cached.frame, start, end)

        fetch_start, fetch_end = start, end
        if cached is not None:
            fetch_start = min(cached.covered_start, start)
            fetch_end = max(cached.covered_end, end)

        frame = self._fetch_daily(figi, fetch_start, fetch_end)
        if self._cache is not None:
            covered_end = min(fetch_end, latest_complete_date())
            self._cache.put_candles(figi, frame, covered_start=fetch_start, covered_end=covered_end)
        return _slice(frame, start, end)

    def _fetch_daily(self, figi: str, start: date, end: date) -> pd.DataFrame:
        """Загружает дневные OHLCV-данные для figi на интервале [start, end] напрямую из API."""
        from_ = datetime(start.year, start.month, start.day, tzinfo=MSK)
        end_exclusive = end + timedelta(days=1)
        to = datetime(end_exclusive.year, end_exclusive.month, end_exclusive.day, tzinfo=MSK)

        rows: list[tuple[pd.Timestamp, float, float, float, float, int]] = []
        with self._client.connect() as services:
            for candle in services.get_all_candles(
                instrument_id=figi,
                from_=from_,
                to=to,
                interval=CandleInterval.CANDLE_INTERVAL_DAY,
            ):
                if not candle.is_complete:
                    continue
                rows.append(
                    (
                        _trading_day(candle.time),
                        to_float(candle.open),
                        to_float(candle.high),
                        to_float(candle.low),
                        to_float(candle.close),
                        int(candle.volume),
                    )
                )
        return _build_frame(rows)


def _build_frame(
    rows: list[tuple[pd.Timestamp, float, float, float, float, int]],
) -> pd.DataFrame:
    if not rows:
        empty = pd.DataFrame(
            {
                "open": pd.Series(dtype="float64"),
                "high": pd.Series(dtype="float64"),
                "low": pd.Series(dtype="float64"),
                "close": pd.Series(dtype="float64"),
                "volume": pd.Series(dtype="int64"),
            }
        )
        empty.index = pd.DatetimeIndex([], name="time")
        return empty

    frame = pd.DataFrame(rows, columns=["time", *OHLCV_COLUMNS])
    frame = frame.drop_duplicates("time", keep="last").set_index("time").sort_index()
    frame.index.name = "time"
    return frame.astype(
        {
            "open": "float64",
            "high": "float64",
            "low": "float64",
            "close": "float64",
            "volume": "int64",
        }
    )


def _slice(frame: pd.DataFrame, start: date, end: date) -> pd.DataFrame:
    """Ограничивает таблицу свечей торговым интервалом ``[start, end]`` включительно."""
    return frame.loc[pd.Timestamp(start) : pd.Timestamp(end)]
