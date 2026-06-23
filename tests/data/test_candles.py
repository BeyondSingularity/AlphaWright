"""
Загрузка свечей: декодирование Quotation, определение торгового дня,
дедупликация и пустые результаты.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest

from backend.data.cache import DataCache
from backend.data.tinvest._common import latest_complete_date
from backend.data.tinvest.candles import OHLCV_COLUMNS, CandlesClient
from backend.data.tinvest.client import TinvestClient
from tests.data.helpers import FakeServices, bind_services, make_candle


def _at(day: str, hour: int = 7) -> datetime:
    """UTC-время свечи: 07:00 UTC = 10:00 MSK, уверенно внутри торгового дня."""
    return datetime.fromisoformat(day).replace(hour=hour, tzinfo=UTC)


def test_decodes_quotation_and_labels_trading_day(
    client: TinvestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    services = FakeServices(
        candles_by_figi={
            "F1": [
                make_candle(_at("2024-01-03"), 100.5, 101.0, 99.5, 100.25, 1000),
                make_candle(_at("2024-01-04"), 100.25, 102.0, 100.0, 101.75, 1200),
            ]
        }
    )
    bind_services(client, services, monkeypatch)
    frame = CandlesClient(client).daily("F1", date(2024, 1, 1), date(2024, 1, 5))

    assert list(frame.columns) == list(OHLCV_COLUMNS)
    assert frame.index.tolist() == [pd.Timestamp("2024-01-03"), pd.Timestamp("2024-01-04")]
    assert frame.loc[pd.Timestamp("2024-01-03"), "close"] == pytest.approx(100.25)
    assert frame.loc[pd.Timestamp("2024-01-04"), "high"] == pytest.approx(102.0)
    assert frame["volume"].tolist() == [1000, 1200]


def test_incomplete_candles_are_skipped(
    client: TinvestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    services = FakeServices(
        candles_by_figi={
            "F1": [
                make_candle(_at("2024-01-03"), 100, 101, 99, 100, 1000),
                make_candle(_at("2024-01-04"), 100, 102, 100, 101, 1200, is_complete=False),
            ]
        }
    )
    bind_services(client, services, monkeypatch)
    frame = CandlesClient(client).daily("F1", date(2024, 1, 1), date(2024, 1, 5))
    assert frame.index.tolist() == [pd.Timestamp("2024-01-03")]


def test_duplicate_days_keep_last(client: TinvestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    services = FakeServices(
        candles_by_figi={
            "F1": [
                make_candle(_at("2024-01-03", hour=7), 100, 101, 99, 100.0, 1000),
                make_candle(_at("2024-01-03", hour=9), 100, 101, 99, 105.0, 1500),
            ]
        }
    )
    bind_services(client, services, monkeypatch)
    frame = CandlesClient(client).daily("F1", date(2024, 1, 1), date(2024, 1, 5))
    assert len(frame) == 1
    assert frame.loc[pd.Timestamp("2024-01-03"), "close"] == pytest.approx(105.0)


def test_empty_result_has_typed_columns(
    client: TinvestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    bind_services(client, FakeServices(candles_by_figi={}), monkeypatch)
    frame = CandlesClient(client).daily("F1", date(2024, 1, 1), date(2024, 1, 5))
    assert frame.empty
    assert list(frame.columns) == list(OHLCV_COLUMNS)
    assert isinstance(frame.index, pd.DatetimeIndex)
    assert str(frame["close"].dtype) == "float64"
    assert str(frame["volume"].dtype) == "int64"


def _flat_candles(days: list[str]) -> list[SimpleNamespace]:
    return [make_candle(_at(day), 100.0, 100.0, 100.0, 100.0, 1000) for day in days]


def test_extending_the_range_refetches_then_hits(
    client: TinvestClient, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    services = FakeServices(
        candles_by_figi={"F1": _flat_candles(["2024-01-03", "2024-01-04", "2024-01-05"])}
    )
    bind_services(client, services, monkeypatch)
    candles = CandlesClient(client, cache=DataCache(tmp_path))

    first = candles.daily("F1", date(2024, 1, 3), date(2024, 1, 4))
    assert first.index.tolist() == [pd.Timestamp("2024-01-03"), pd.Timestamp("2024-01-04")]
    assert services.candle_calls == ["F1"]

    # Расширяем конец диапазона на день -> промах кэша ->
    # повторная загрузка непрерывного интервала [01-03, 01-05].
    extended = candles.daily("F1", date(2024, 1, 3), date(2024, 1, 5))
    assert extended.index.tolist() == [
        pd.Timestamp(d) for d in ("2024-01-03", "2024-01-04", "2024-01-05")
    ]
    assert services.candle_calls == ["F1", "F1"]

    # Теперь диапазон полностью покрыт -> попадание в кэш, новой загрузки нет.
    candles.daily("F1", date(2024, 1, 3), date(2024, 1, 5))
    assert services.candle_calls == ["F1", "F1"]


def test_future_end_clamps_recorded_coverage(
    client: TinvestClient, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Будущая дата окончания не должна записываться как покрытая.
    Иначе реальные свечи за эти дни позже ошибочно считались бы найденными в кэше.
    Покрытие ограничивается последним завершенным торговым днем.
    """
    services = FakeServices(candles_by_figi={"F1": _flat_candles(["2024-01-03", "2024-01-04"])})
    bind_services(client, services, monkeypatch)
    cache = DataCache(tmp_path)
    future = date.today() + timedelta(days=400)

    CandlesClient(client, cache=cache).daily("F1", date(2024, 1, 3), future)
    cached = cache.get_candles("F1")
    assert cached is not None
    assert cached.covered_end == latest_complete_date()  # ограничено, а не равно будущей дате


def test_past_end_coverage_is_not_clamped(
    client: TinvestClient, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Прошедшая завершенная дата окончания записывается как есть.
    Поэтому конец диапазона, попавший на выходной или праздник, тоже затем дает
    попадание в кэш.
    """
    services = FakeServices(candles_by_figi={"F1": _flat_candles(["2024-01-03", "2024-01-04"])})
    bind_services(client, services, monkeypatch)
    cache = DataCache(tmp_path)

    CandlesClient(client, cache=cache).daily("F1", date(2024, 1, 3), date(2024, 1, 5))
    cached = cache.get_candles("F1")
    assert cached is not None
    assert cached.covered_end == date(2024, 1, 5)  # прошедшая дата сохранена как есть


def test_disjoint_requests_keep_coverage_contiguous(
    client: TinvestClient, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Регрессионный тест: разрыв между диапазонами не должен становиться ложным попаданием."""
    days = ["2024-01-01", "2024-01-02", "2024-01-04", "2024-01-05", "2024-01-08", "2024-01-10"]
    services = FakeServices(candles_by_figi={"F1": _flat_candles(days)})
    bind_services(client, services, monkeypatch)
    candles = CandlesClient(client, cache=DataCache(tmp_path))

    candles.daily("F1", date(2024, 1, 1), date(2024, 1, 2))  # покрытие [01-01, 01-02]
    candles.daily(
        "F1", date(2024, 1, 8), date(2024, 1, 10)
    )  # непересекающийся диапазон -> загрузка интервала [01-01, 01-10]
    assert services.candle_calls == ["F1", "F1"]

    # Запрос внутри прежнего разрыва должен быть корректным попаданием в кэш,
    # а не тихим пустым результатом.
    middle = candles.daily("F1", date(2024, 1, 4), date(2024, 1, 5))
    assert services.candle_calls == ["F1", "F1"]  # из кэша, без повторной загрузки
    assert middle.index.tolist() == [pd.Timestamp("2024-01-04"), pd.Timestamp("2024-01-05")]
