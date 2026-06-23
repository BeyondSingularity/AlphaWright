"""Разрешение вселенной инструментов: пресеты, пользовательские списки и ошибки."""

from __future__ import annotations

import pytest

from backend.data.universe import PRESETS, UnknownUniverseError, resolve_universe


def test_preset_resolves_to_named_universe() -> None:
    universe = resolve_universe("top10_moex")
    assert universe.name == "top10_moex"
    assert len(universe.tickers) == 10
    assert "SBER" in universe.tickers


def test_presets_are_nested() -> None:
    top10 = resolve_universe("top10_moex").tickers
    top30 = resolve_universe("top30_moex").tickers
    top50 = resolve_universe("top50_moex").tickers
    assert len(top10) == 10
    assert len(top30) == 30
    assert len(top50) == 50
    assert top30[:10] == top10
    assert top50[:30] == top30


def test_preset_tickers_are_unique() -> None:
    for name, tickers in PRESETS.items():
        assert len(set(tickers)) == len(tickers), f"duplicate ticker in {name}"


def test_custom_ticker_list() -> None:
    universe = resolve_universe(["YDEX", "OZON"])
    assert universe.name == "custom"
    assert universe.tickers == ("YDEX", "OZON")


def test_unknown_preset_raises() -> None:
    with pytest.raises(UnknownUniverseError):
        resolve_universe("top100_moex")


def test_empty_custom_universe_raises() -> None:
    with pytest.raises(ValueError, match="at least one ticker"):
        resolve_universe([])
