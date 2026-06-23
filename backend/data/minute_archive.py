"""Адаптер минутного архива: цена исполнения в 10:05 для replay.

Replay исполняет каждую дневную ребалансировку по реальной цене на **10:05 MSK** —
в момент исполнения в основной торговой сессии. Для каждого
инструмента и каждого дня нужна одна внутридневная цена, которой нет в дневной
истории OHLCV, поэтому она берётся из bulk-архива минутных свечей T-Invest
(годовые CSV-файлы по отдельным инструментам). Мы сохраняем только то, что нужно
для replay: одну цену исполнения для каждой пары ``(торговый день, инструмент)``.
Итоговая сокращённая таблица имеет широкий формат: строки — торговые дни,
столбцы — тикеры, ячейки — open свечи на 10:05. Она кэшируется одним файлом
Parquet: небольшим, неизменяемым и с той же формой T×N, с которой работает
остальная система.

Этот модуль отвечает за часть **сокращения и сохранения** данных; она не зависит
от внешних эффектов и покрыта модульными тестами. Массовая загрузка архива
из сети с учётом ограничений частоты запросов вынесена отдельно — в команду
``warm-replay-cache``, построенную поверх :func:`execution_prices`.
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from datetime import date, time, timedelta

import pandas as pd

from backend.data.cache import DataCache
from backend.data.tinvest._common import MSK

#: Момент исполнения — 10:05 MSK
EXECUTION_TIME = time(10, 5)

#: Интервал после момента исполнения, в течение которого принимается первая доступная сделка
EXECUTION_WINDOW = timedelta(minutes=10)

#: Кэшированная широкая таблица цен исполнения: строки — торговые дни, столбцы — тикеры.
_TABLE = "minute_exec_1005"


def parse_minute_opens(text: str) -> Iterator[tuple[pd.Timestamp, float]]:
    """Возвращает ``(msk_timestamp, open)`` из текста архивного CSV одного инструмента.

    Строки архива не имеют заголовка и разделены точкой с запятой:
    ``uid;utc;open;close;high;low;volume``. Нужны только время и **open**;
    время в UTC переводится во временную зону торгов MOEX (MSK).
    """
    for line in text.splitlines():
        if not line.strip():
            continue
        fields = line.split(";")
        if len(fields) < 3:
            continue
        stamp = pd.Timestamp(fields[1])
        stamp = stamp.tz_localize("UTC") if stamp.tzinfo is None else stamp.tz_convert("UTC")
        yield stamp.tz_convert(MSK), float(fields[2])


def execution_prices(
    text: str, *, exec_time: time = EXECUTION_TIME, window: timedelta = EXECUTION_WINDOW
) -> dict[pd.Timestamp, float]:
    """Одна цена исполнения за торговый день из архивного CSV одного инструмента.

    Для каждого торгового дня по MSK берётся **open первой свечи не раньше**
    ``exec_time`` и в пределах ``window``. Обычно это свеча на 10:05; если её нет,
    используется следующая доступная сделка — запасной вариант для малоликвидных
    инструментов. Дни без сделок в заданном интервале пропускаются, поэтому вызывающий
    код оставляет там NaN. Метки дней задаются как tz-naive Timestamp на начало дня,
    что совпадает с индексом дневных свечей и позволяет точно выровнять данные.
    """
    best: dict[pd.Timestamp, tuple[pd.Timestamp, float]] = {}
    start_sec = exec_time.hour * 3600 + exec_time.minute * 60 + exec_time.second
    end_sec = start_sec + int(window.total_seconds())
    for stamp, open_ in parse_minute_opens(text):
        seconds = stamp.hour * 3600 + stamp.minute * 60 + stamp.second
        if not start_sec <= seconds < end_sec:
            continue
        day = stamp.normalize().tz_localize(None)
        if day not in best or stamp < best[day][0]:
            best[day] = (stamp, open_)
    return {day: open_ for day, (_stamp, open_) in best.items()}


class MinuteArchive:
    """Хранит и отдаёт сокращённую таблицу цен исполнения на 10:05 в одном Parquet."""

    def __init__(self, cache: DataCache) -> None:
        self._cache = cache

    def read(self, tickers: Sequence[str], start: date, end: date) -> pd.DataFrame:
        """Цены исполнения для ``tickers`` за период ``[start, end]`` в виде T×N-таблицы.

        Строки — кэшированные торговые дни внутри заданного диапазона; столбцы в точности
        соответствуют ``tickers``. Если по тикеру нет данных в кэше, для него создаётся
        полностью пустой столбец с NaN. Поэтому результат по построению выровнен
        относительно зафиксированного набора инструментов replay.
        """
        table = self._cache.get_table(_TABLE)
        if table is None:
            empty = pd.DataFrame(columns=list(tickers))
            empty.index = pd.DatetimeIndex([], name="time")
            return empty
        sliced = table.loc[pd.Timestamp(start) : pd.Timestamp(end)]
        return sliced.reindex(columns=list(tickers))

    def update(self, prices_by_ticker: dict[str, dict[pd.Timestamp, float]]) -> None:
        """Объединяет данные отдельных тикеров ``{day: price}`` с широкой таблицей (upsert).

        При пересечении **новые** значения имеют приоритет: повторная загрузка текущего
        года обновляет недавние дни, а существующие ячейки заполняют остальные данные.
        За счёт этого ``warm-replay-cache`` работает инкрементально и идемпотентно.
        """
        if not prices_by_ticker:
            return
        new = pd.DataFrame(prices_by_ticker)
        new.index = pd.DatetimeIndex(new.index, name="time")
        existing = self._cache.get_table(_TABLE)
        combined = new.combine_first(existing) if existing is not None else new
        self._cache.put_table(_TABLE, combined.sort_index())
