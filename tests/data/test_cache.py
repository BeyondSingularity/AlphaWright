"""Дисковый кэш: сохранение и чтение parquet, учет покрытия и очистка."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd

from backend.data.cache import DataCache


def _frame() -> pd.DataFrame:
    index = pd.DatetimeIndex([pd.Timestamp("2024-01-03"), pd.Timestamp("2024-01-04")], name="time")
    return pd.DataFrame(
        {
            "open": [100.0, 102.0],
            "high": [101.0, 103.0],
            "low": [99.0, 101.0],
            "close": [100.5, 102.5],
            "volume": [1000, 1100],
        },
        index=index,
    )


def test_candles_round_trip_is_lossless(tmp_path: Path) -> None:
    cache = DataCache(tmp_path)
    original = _frame()
    cache.put_candles(
        "FIGI1", original, covered_start=date(2024, 1, 1), covered_end=date(2024, 1, 4)
    )

    cached = cache.get_candles("FIGI1")
    assert cached is not None
    pd.testing.assert_frame_equal(cached.frame, original)
    assert cached.covered_start == date(2024, 1, 1)
    assert cached.covered_end == date(2024, 1, 4)


def test_missing_candles_returns_none(tmp_path: Path) -> None:
    assert DataCache(tmp_path).get_candles("UNKNOWN") is None


def test_coverage_persists_across_instances(tmp_path: Path) -> None:
    DataCache(tmp_path).put_candles(
        "FIGI1", _frame(), covered_start=date(2024, 1, 1), covered_end=date(2024, 1, 4)
    )
    # Новый объект кэша поверх того же каталога по-прежнему видит данные и покрытие.
    reopened = DataCache(tmp_path).get_candles("FIGI1")
    assert reopened is not None
    assert reopened.covered_end == date(2024, 1, 4)


def test_table_round_trip(tmp_path: Path) -> None:
    cache = DataCache(tmp_path)
    table = pd.DataFrame({"figi": ["F1"], "ticker": ["SBER"]})
    assert cache.get_table("instruments") is None
    cache.put_table("instruments", table)
    pd.testing.assert_frame_equal(cache.get_table("instruments"), table)


def test_clear_wipes_everything(tmp_path: Path) -> None:
    cache = DataCache(tmp_path / "market_data")
    cache.put_candles(
        "FIGI1", _frame(), covered_start=date(2024, 1, 1), covered_end=date(2024, 1, 4)
    )
    assert cache.root.exists()
    cache.clear()
    assert not cache.root.exists()
    assert cache.get_candles("FIGI1") is None
