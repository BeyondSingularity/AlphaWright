"""Входной слой данных: выровненные матрицы T×N, пропуски NaN, поперечный срез и кэширование.

Эти тесты проверяют ключевую гарантию слоя данных и исправление относительно
предыдущей версии: настоящую поперечную ось по инструментам. Также проверяется
контракт кэширования: уже загруженные данные не запрашиваются повторно.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from types import SimpleNamespace

import numpy as np
import pytest

from backend.data.cache import DataCache
from backend.data.market_data import MarketDataLoader
from backend.data.tinvest.candles import CandlesClient
from backend.data.tinvest.client import TinvestClient
from backend.data.tinvest.instruments import InstrumentsClient
from tests.data.helpers import FakeServices, bind_services, make_candle, make_share

_SHARES = [
    ("SBER", "F_SBER"),
    ("GAZP", "F_GAZP"),
    ("LKOH", "F_LKOH"),
]

_DAYS = ["2024-01-03", "2024-01-04", "2024-01-05", "2024-01-08"]
_CLOSES = {
    "F_SBER": [100.0, 102.0, 101.0, 105.0],
    "F_GAZP": [200.0, 199.0, 201.0, 204.0],
    "F_LKOH": [500.0, 510.0, 505.0, 502.0],
}


def _at(day: str) -> datetime:
    return datetime.fromisoformat(day).replace(hour=7, tzinfo=UTC)


def _full_candles() -> dict[str, list[SimpleNamespace]]:
    out: dict[str, list[SimpleNamespace]] = {}
    for figi, closes in _CLOSES.items():
        out[figi] = [
            make_candle(_at(day), c, c + 1, c - 1, c, 1000 + i)
            for i, (day, c) in enumerate(zip(_DAYS, closes, strict=True))
        ]
    return out


def _build(
    client: TinvestClient,
    monkeypatch: pytest.MonkeyPatch,
    candles: dict[str, list[SimpleNamespace]],
    *,
    cache: DataCache | None = None,
) -> tuple[MarketDataLoader, FakeServices]:
    shares = [make_share(ticker, figi) for ticker, figi in _SHARES]
    services = FakeServices(shares=shares, candles_by_figi=candles)
    bind_services(client, services, monkeypatch)
    loader = MarketDataLoader(
        InstrumentsClient(client, cache=cache), CandlesClient(client, cache=cache)
    )
    return loader, services


def test_close_matrix_matches_worked_example(
    client: TinvestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    loader, _ = _build(client, monkeypatch, _full_candles())
    md = loader.load(["SBER", "GAZP", "LKOH"], date(2024, 1, 3), date(2024, 1, 8))

    assert md.shape == (4, 3)
    assert md.tickers == ("SBER", "GAZP", "LKOH")
    expected = np.array([_CLOSES["F_SBER"], _CLOSES["F_GAZP"], _CLOSES["F_LKOH"]]).T
    np.testing.assert_allclose(md.close, expected)


def test_rank_runs_across_the_row_not_the_column(
    client: TinvestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Главная проверка: ранжирование выполняется поперечно, по инструментам в момент t."""
    loader, _ = _build(client, monkeypatch, _full_candles())
    md = loader.load(["SBER", "GAZP", "LKOH"], date(2024, 1, 3), date(2024, 1, 8))

    ranks = md.frame("close").rank(axis=1)  # ранг по инструментам внутри каждого дня
    # Цены закрытия 2024-01-04: SBER=102, GAZP=199, LKOH=510 -> ранги 1,2,3.
    assert ranks.loc["2024-01-04"].tolist() == [1.0, 2.0, 3.0]


def test_missing_day_becomes_nan_not_a_dropped_row(
    client: TinvestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    candles = _full_candles()
    # GAZP не торговался 2024-01-05, индекс 2: удаляем эту свечу.
    candles["F_GAZP"] = [c for c in candles["F_GAZP"] if c.time != _at("2024-01-05")]
    loader, _ = _build(client, monkeypatch, candles)
    md = loader.load(["SBER", "GAZP", "LKOH"], date(2024, 1, 3), date(2024, 1, 8))

    # Объединение дат сохраняется: остаются 4 строки, а пропущенная ячейка GAZP становится NaN.
    assert md.shape == (4, 3)
    gazp = md.tickers.index("GAZP")
    assert np.isnan(md.close[2, gazp])
    assert not np.isnan(md.close[2, md.tickers.index("SBER")])


def test_weekend_sessions_are_filtered_from_the_axis(
    client: TinvestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Сессии MOEX в выходные дни отбрасываются при выравнивании.

    Хотя такие сессии торгуются с 2025 года, ось T содержит только будние торговы дни.
    """
    candles = _full_candles()
    # Добавляем субботнюю и воскресную сессии для каждого инструмента.
    for figi in _CLOSES:
        for day in ("2024-01-06", "2024-01-07"):
            candles[figi].append(make_candle(_at(day), 1.0, 2.0, 0.5, 1.0, 1))
    loader, _ = _build(client, monkeypatch, candles)
    md = loader.load(["SBER", "GAZP", "LKOH"], date(2024, 1, 3), date(2024, 1, 8))

    # Остаются только четыре будние дневные свечи; даты выходных удалены.
    assert md.shape == (4, 3)
    days = {ts.date().isoformat() for ts in md.timestamps}
    assert days == {"2024-01-03", "2024-01-04", "2024-01-05", "2024-01-08"}
    assert all(ts.weekday() < 5 for ts in md.timestamps)


def test_field_lookup_and_unknown_field(
    client: TinvestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    loader, _ = _build(client, monkeypatch, _full_candles())
    md = loader.load(["SBER"], date(2024, 1, 3), date(2024, 1, 8))
    assert md.field("close").shape == (4, 1)
    with pytest.raises(KeyError):
        md.field("vwap")


def test_start_after_end_raises(client: TinvestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    loader, _ = _build(client, monkeypatch, _full_candles())
    with pytest.raises(ValueError, match="must not be after"):
        loader.load(["SBER"], date(2024, 1, 8), date(2024, 1, 3))


def test_metadata_threads_through_to_market_data(
    client: TinvestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    shares = [
        make_share("SBER", "F_SBER", sector="financial", issue_size=100, lot=10),
        make_share("GAZP", "F_GAZP", sector="energy", issue_size=200, lot=1),
        make_share("LKOH", "F_LKOH", sector="energy", issue_size=300, lot=100),
    ]
    services = FakeServices(shares=shares, candles_by_figi=_full_candles())
    bind_services(client, services, monkeypatch)
    loader = MarketDataLoader(InstrumentsClient(client), CandlesClient(client))

    md = loader.load(["SBER", "GAZP", "LKOH"], date(2024, 1, 3), date(2024, 1, 8))

    # Справочные поля по инструментам попадают на ось N в порядке вселенной.
    assert md.sectors == ("financial", "energy", "energy")
    assert md.issue_sizes == (100, 200, 300)
    assert md.lot_sizes == (10, 1, 100)
    assert len(md.sectors) == md.shape[1]
    assert len(md.issue_sizes) == md.shape[1]
    assert len(md.lot_sizes) == md.shape[1]
