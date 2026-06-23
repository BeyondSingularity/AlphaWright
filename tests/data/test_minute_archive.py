"""Unit-тесты ядра минутного архива: обрезка, сохранение и чтение без сети."""

from __future__ import annotations

from datetime import date

import pandas as pd

from backend.data.cache import DataCache
from backend.data.minute_archive import MinuteArchive, execution_prices

# Строки архива без заголовка: uid;utc;open;close;high;low;volume (UTC; 07:05Z == 10:05 MSK).
_CSV = "\n".join(
    [
        "u;2024-01-03T07:00:00Z;99.0;99;99;99;10",  # 10:00 MSK — до окна
        "u;2024-01-03T07:05:00Z;101.5;102;103;100;5000",  # 10:05 MSK — цена исполнения
        "u;2024-01-03T07:06:00Z;101.9;102;103;100;5000",  # 10:06 MSK — позже, игнорируется
        "u;2024-01-04T07:07:00Z;200.0;201;201;199;7000",  # нет 10:05; 10:07 — первая цена в окне
        "u;2024-01-05T07:20:00Z;300.0;300;300;300;3000",  # 10:20 MSK — вне окна
        "",
    ]
)


def test_execution_prices_picks_1005_open_then_first_in_window() -> None:
    prices = execution_prices(_CSV)
    assert prices[pd.Timestamp("2024-01-03")] == 101.5  # exact 10:05 open
    assert prices[pd.Timestamp("2024-01-04")] == 200.0  # берем первую цену после 10:05
    assert pd.Timestamp("2024-01-05") not in prices  # нет значений в окне 10:05–10:15


def test_archive_round_trip_slice_and_universe_reindex(tmp_path: object) -> None:
    archive = MinuteArchive(DataCache(tmp_path))  # type: ignore[arg-type]
    archive.update(
        {
            "SBER": {pd.Timestamp("2024-01-03"): 101.5, pd.Timestamp("2024-01-04"): 102.0},
            "GAZP": {pd.Timestamp("2024-01-03"): 200.0},
        }
    )

    frame = archive.read(["SBER", "LKOH"], date(2024, 1, 3), date(2024, 1, 4))

    assert list(frame.columns) == ["SBER", "LKOH"]  # перестроено под запрошенную вселенную
    assert frame.loc[pd.Timestamp("2024-01-03"), "SBER"] == 101.5
    assert pd.isna(
        frame.loc[pd.Timestamp("2024-01-03"), "LKOH"]
    )  # тикера нет в кэше -> колонка NaN
    assert "GAZP" not in frame.columns  # не входит в запрошенную вселенную


def test_update_is_an_upsert_new_wins_on_overlap(tmp_path: object) -> None:
    archive = MinuteArchive(DataCache(tmp_path))  # type: ignore[arg-type]
    archive.update({"SBER": {pd.Timestamp("2024-01-03"): 101.5}})
    archive.update(
        {
            "SBER": {pd.Timestamp("2024-01-03"): 999.0, pd.Timestamp("2024-01-04"): 102.0},
            "GAZP": {pd.Timestamp("2024-01-03"): 200.0},
        }
    )

    frame = archive.read(["SBER", "GAZP"], date(2024, 1, 3), date(2024, 1, 4))
    assert frame.loc[pd.Timestamp("2024-01-03"), "SBER"] == 999.0  # новое значение победило
    assert frame.loc[pd.Timestamp("2024-01-04"), "SBER"] == 102.0  # добавлен новый день
    assert frame.loc[pd.Timestamp("2024-01-03"), "GAZP"] == 200.0  # добавлен новый тикер
