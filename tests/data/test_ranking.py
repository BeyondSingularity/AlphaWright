"""Ранжирование по обороту: метрика, валюта и фильтр минимального числа дней."""

from __future__ import annotations

from datetime import UTC, date, datetime
from types import SimpleNamespace

import pandas as pd
import pytest

from backend.data.ranking import median_daily_turnover, rank_by_turnover
from backend.data.tinvest.candles import CandlesClient
from backend.data.tinvest.client import TinvestClient
from backend.data.tinvest.instruments import InstrumentsClient
from tests.data.helpers import FakeServices, bind_services, make_candle, make_share


def test_median_daily_turnover_uses_close_times_volume_times_lot() -> None:
    frame = pd.DataFrame(
        {
            "open": [10.0, 10.0, 10.0],
            "high": [10.0, 10.0, 10.0],
            "low": [10.0, 10.0, 10.0],
            "close": [10.0, 20.0, 30.0],
            "volume": [100, 100, 100],
        }
    )
    # оборот за день = close * volume * lot = [10*100*5, 20*100*5, 30*100*5] = [5000, 10000, 15000]
    turnover, days = median_daily_turnover(frame, lot=5)
    assert turnover == 10000.0
    assert days == 3


def test_empty_frame_scores_zero() -> None:
    assert median_daily_turnover(pd.DataFrame(), lot=1) == (0.0, 0)


def _at(day: str) -> datetime:
    return datetime.fromisoformat(day).replace(hour=7, tzinfo=UTC)


def _candles(closes_volumes: list[tuple[str, float, int]]) -> list[SimpleNamespace]:
    return [make_candle(_at(day), c, c, c, c, v) for day, c, v in closes_volumes]


def test_ranking_orders_by_turnover_and_applies_filters(
    client: TinvestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    services = FakeServices(
        shares=[
            make_share("BIG", "F_BIG"),  # максимальный оборот
            make_share("MID", "F_MID"),  # средний оборот
            make_share("USDX", "F_USDX", currency="usd"),  # исключается: не RUB
            make_share("THIN", "F_THIN"),  # исключается: слишком мало дней
        ],
        candles_by_figi={
            "F_BIG": _candles([("2024-01-03", 100.0, 1000), ("2024-01-04", 100.0, 1000)]),
            "F_MID": _candles([("2024-01-03", 10.0, 1000), ("2024-01-04", 10.0, 1000)]),
            "F_USDX": _candles([("2024-01-03", 999.0, 9999), ("2024-01-04", 999.0, 9999)]),
            "F_THIN": _candles([("2024-01-03", 50.0, 1000)]),  # только 1 день
        },
    )
    bind_services(client, services, monkeypatch)
    instruments = InstrumentsClient(client)
    candles = CandlesClient(client)

    ranks = rank_by_turnover(instruments, candles, date(2024, 1, 1), date(2024, 1, 31), min_days=2)

    tickers = [r.ticker for r in ranks]
    assert tickers == ["BIG", "MID"]  # USDX по валюте и THIN по min_days отфильтрованы
    assert ranks[0].median_turnover > ranks[1].median_turnover
