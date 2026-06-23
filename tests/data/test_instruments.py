"""Инструменты: фильтрация акций MOEX, сопоставление тикеров с FIGI и поведение кэша."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from backend.data.cache import DataCache
from backend.data.tinvest.client import TinvestClient
from backend.data.tinvest.instruments import InstrumentsClient, TickerNotFoundError
from tests.data.helpers import FakeServices, bind_services, make_share


def _services() -> FakeServices:
    return FakeServices(
        shares=[
            make_share("SBER", "BBG004730N88"),
            make_share("GAZP", "BBG004730RP0"),
            make_share("AAPL", "BBG000B9XRY4", on_moex=False),  # не MOEX, отфильтровывается
        ]
    )


def test_only_moex_shares_are_returned(
    client: TinvestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    bind_services(client, _services(), monkeypatch)
    shares = InstrumentsClient(client).moex_shares()
    tickers = {s.ticker for s in shares}
    assert tickers == {"SBER", "GAZP"}


def test_resolve_preserves_order(client: TinvestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    bind_services(client, _services(), monkeypatch)
    infos = InstrumentsClient(client).resolve(["GAZP", "SBER"])
    assert [i.ticker for i in infos] == ["GAZP", "SBER"]


def test_figi_for_ticker(client: TinvestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    bind_services(client, _services(), monkeypatch)
    assert InstrumentsClient(client).figi_for("SBER") == "BBG004730N88"


def test_unknown_ticker_raises_with_names(
    client: TinvestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    bind_services(client, _services(), monkeypatch)
    with pytest.raises(TickerNotFoundError) as excinfo:
        InstrumentsClient(client).resolve(["SBER", "NOPE", "ZZZ"])
    assert excinfo.value.tickers == ("NOPE", "ZZZ")


def test_by_ticker_is_memoized(client: TinvestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    services = _services()
    bind_services(client, services, monkeypatch)
    instruments = InstrumentsClient(client)
    instruments.by_ticker()
    instruments.by_ticker()
    assert services.shares_calls == 1  # второй вызов обслужен из памяти


def test_second_client_uses_disk_cache_not_api(
    client: TinvestClient, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    services = _services()
    bind_services(client, services, monkeypatch)
    cache = DataCache(tmp_path)

    InstrumentsClient(client, cache=cache).moex_shares()  # заполняет дисковый кэш
    assert services.shares_calls == 1

    # Новый клиент поверх того же кэша не должен снова обращаться к API.
    fresh = InstrumentsClient(client, cache=cache)
    shares = fresh.moex_shares()
    assert services.shares_calls == 1
    assert {s.ticker for s in shares} == {"SBER", "GAZP"}


def test_sector_and_issue_size_survive_disk_cache(
    client: TinvestClient, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    services = FakeServices(
        shares=[make_share("SBER", "F_SBER", sector="financial", issue_size=21_586_948_000)]
    )
    bind_services(client, services, monkeypatch)
    cache = DataCache(tmp_path)

    InstrumentsClient(client, cache=cache).moex_shares()  # заполняет дисковый кэш
    info = InstrumentsClient(client, cache=cache).moex_shares()[0]  # читаем обратно из parquet
    assert services.shares_calls == 1  # обслужено с диска, без повторной загрузки
    assert info.sector == "financial"
    assert (
        info.issue_size == 21_586_948_000
    )  # большое целое число сохраняется после записи и чтения


def test_stale_cache_missing_a_column_refetches(
    client: TinvestClient, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    services = _services()
    bind_services(client, services, monkeypatch)
    cache = DataCache(tmp_path)
    # Кэш был записан до появления новой колонки, например `uid`: нужно заново загрузить данные
    cache.put_table("moex_shares", pd.DataFrame({"figi": ["X"], "ticker": ["OLD"]}))

    shares = InstrumentsClient(client, cache=cache).moex_shares()

    assert services.shares_calls == 1  # повторно загружено из API
    assert {s.ticker for s in shares} == {"SBER", "GAZP"}
