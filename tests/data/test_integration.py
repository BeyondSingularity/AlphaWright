"""Интеграционный тест с настоящим API T-Invest.

Тест пропускается, если ``TINVEST_TOKEN`` не задан, поэтому CI и локальные запуски
без сети не обращаются к внешнему API. Локальный запуск::

    TINVEST_TOKEN=... uv run pytest tests/data/test_integration.py -v
"""

from __future__ import annotations

import os
from datetime import date, timedelta

import pytest

from backend.data.market_data import MarketDataLoader
from backend.data.tinvest.candles import OHLCV_COLUMNS, CandlesClient
from backend.data.tinvest.client import TinvestClient
from backend.data.tinvest.instruments import InstrumentsClient
from backend.data.universe import PRESETS

pytestmark = pytest.mark.skipif(
    not os.environ.get("TINVEST_TOKEN"),
    reason="set TINVEST_TOKEN to run the live T-Invest integration test",
)


@pytest.fixture
def loader() -> MarketDataLoader:
    client = TinvestClient.from_env()
    return MarketDataLoader(InstrumentsClient(client), CandlesClient(client))


def test_fetch_one_ticker_one_recent_window(loader: MarketDataLoader) -> None:
    end = date.today()
    start = end - timedelta(days=10)
    md = loader.load(["SBER"], start, end)

    assert md.tickers == ("SBER",)
    assert md.figis[0].startswith("BBG")  # SBER has a real FIGI
    assert md.shape[0] >= 1  # at least one trading day in a 10-day window
    for field in OHLCV_COLUMNS:
        assert md.field(field).shape == md.shape


def test_all_preset_tickers_resolve() -> None:
    """Проверяет вручную отобранные пресеты: каждый тикер должен существовать на MOEX сегодня.

    top50 является надмножеством top10 и top30, поэтому его разрешение проверяет
    все три пресета. Ошибка здесь означает, что инструмент был исключен из листинга
    или приостановлен и список нужно обновить.
    """
    instruments = InstrumentsClient(TinvestClient.from_env())
    resolved = instruments.resolve(PRESETS["top50_moex"])
    assert len(resolved) == 50
