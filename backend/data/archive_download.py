"""Загрузка архива минутных свечей T-Invest и подготовка данных для replay cache.

Архив расположен по адресу ``invest-public-api.tinkoff.ru/history-data``: один **ZIP**
на инструмент и год, с авторизацией через Bearer-token. Каждый ZIP содержит набор
дневных CSV-файлов с минутными свечами в формате
``uid;UTC;open;close;high;low;volume;``. Для каждой пары ``(uid, year)`` архив
загружается, после чего из него оставляется только **цена исполнения на 10:05**
за каждый день через :func:`backend.data.minute_archive.execution_prices`.
Результат сохраняется в широкую Parquet-таблицу. Данные по всему MOEX предварительно
формируются один раз и фиксируются в проекте; команда ``warm-replay-cache`` повторно
загружает текущий год, чтобы обновить кэш.

Это сетевая часть работы с архивом. Чистая логика извлечения и сохранения данных
находится в :mod:`backend.data.minute_archive`.
"""

from __future__ import annotations

import io
import logging
import time
import urllib.error
import urllib.request
import zipfile
from collections.abc import Callable, Iterable, Sequence

import pandas as pd

from backend.data.minute_archive import MinuteArchive, execution_prices
from backend.data.tinvest.instruments import InstrumentInfo

logger = logging.getLogger(__name__)

_ARCHIVE_URL = "https://invest-public-api.tinkoff.ru/history-data"
_RATE_LIMIT_WAIT_SECONDS = 60


def fetch_year_csv(uid: str, year: int, token: str) -> str | None:
    """Загружает ZIP-архив по одному инструменту и году, возвращая объединенный текст CSV.

    Возвращает ``None``, если у брокера нет данных по этому инструменту и году
    (HTTP 404). При ``429`` — сигнале rate-limit со стороны архива — один раз
    ожидает 60 секунд и повторяет запрос.
    """
    url = f"{_ARCHIVE_URL}?instrumentId={uid}&year={year}"
    request = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})  # noqa: S310
    for attempt in (1, 2):
        try:
            with urllib.request.urlopen(request, timeout=120) as response:  # noqa: S310
                payload = response.read()
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return None
            if exc.code == 429 and attempt == 1:
                logger.info("archive rate-limited (429); waiting %ds", _RATE_LIMIT_WAIT_SECONDS)
                time.sleep(_RATE_LIMIT_WAIT_SECONDS)
                continue
            raise
        with zipfile.ZipFile(io.BytesIO(payload)) as archive_zip:
            return "\n".join(
                archive_zip.read(name).decode("utf-8", "replace") for name in archive_zip.namelist()
            )
    return None


def warm_archive(
    infos: Sequence[InstrumentInfo],
    years: Iterable[int],
    token: str,
    archive: MinuteArchive,
    *,
    on_progress: Callable[[InstrumentInfo], None] | None = None,
) -> None:
    """Загружает и обрезает архив по каждому инструменту за указанные ``years`` в ``archive``.

    Для каждого инструмента собирается набор ``{day: цена на 10:05}``, после чего
    широкая таблица записывается **один раз** в конце. Поэтому Parquet-файл
    перезаписывается один раз за запуск, а не после каждого инструмента.
    """
    year_list = list(years)
    table: dict[str, dict[pd.Timestamp, float]] = {}
    for info in infos:
        prices: dict[pd.Timestamp, float] = {}
        for year in year_list:
            text = fetch_year_csv(info.uid, year, token)
            if text:
                prices.update(execution_prices(text))
        if prices:
            table[info.ticker] = prices
        if on_progress is not None:
            on_progress(info)
    archive.update(table)
