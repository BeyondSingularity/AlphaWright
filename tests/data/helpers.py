"""Общие заглушки для unit-тестов слоя данных.

SDK здесь никогда не вызывается по-настоящему: тест подменяет ``TinvestClient.connect``,
чтобы он возвращал ``FakeServices`` с вручную собранными акциями и свечами. Благодаря
этому unit-тесты не используют сеть и не зависят от SDK в CI.
"""

from __future__ import annotations

import contextlib
from collections.abc import Iterator
from datetime import datetime
from types import SimpleNamespace

import pytest
from t_tech.invest.grpc.common import Quotation
from t_tech.invest.grpc.instruments import RealExchange

from backend.data.tinvest.client import TinvestClient


def quotation(value: float) -> Quotation:
    """Создает настоящий SDK-объект ``Quotation`` из float: units и nano."""
    units = int(value)
    nano = int(round((value - units) * 1e9))
    return Quotation(units=units, nano=nano)


def make_share(
    ticker: str,
    figi: str,
    *,
    on_moex: bool = True,
    name: str = "",
    currency: str = "rub",
    lot: int = 1,
    sector: str = "financial",
    issue_size: int = 1_000_000,
    short_enabled: bool = True,
    uid: str = "",
) -> SimpleNamespace:
    return SimpleNamespace(
        ticker=ticker,
        figi=figi,
        uid=uid or f"uid-{ticker}",
        name=name or ticker,
        currency=currency,
        lot=lot,
        sector=sector,
        issue_size=issue_size,
        short_enabled_flag=short_enabled,
        real_exchange=(
            RealExchange.REAL_EXCHANGE_MOEX if on_moex else RealExchange.REAL_EXCHANGE_RTS
        ),
    )


def make_candle(
    time: datetime,
    open_: float,
    high: float,
    low: float,
    close: float,
    volume: int,
    *,
    is_complete: bool = True,
) -> SimpleNamespace:
    return SimpleNamespace(
        time=time,
        open=quotation(open_),
        high=quotation(high),
        low=quotation(low),
        close=quotation(close),
        volume=volume,
        is_complete=is_complete,
    )


class FakeServices:
    """Замена SDK-объекта ``Services``, записывающая вызовы для проверок."""

    def __init__(
        self,
        shares: list[SimpleNamespace] | None = None,
        candles_by_figi: dict[str, list[SimpleNamespace]] | None = None,
    ) -> None:
        self._shares = shares or []
        self._candles = candles_by_figi or {}
        self.shares_calls = 0
        self.candle_calls: list[str] = []
        self.instruments = SimpleNamespace(shares=self._shares_method)

    def _shares_method(self, _request: object = None) -> SimpleNamespace:
        # Новый SDK: instruments.shares принимает позиционный InstrumentsRequest.
        self.shares_calls += 1
        return SimpleNamespace(instruments=self._shares)

    def get_all_candles(
        self, *, instrument_id: str, from_: datetime, to: datetime, interval: object
    ) -> Iterator[SimpleNamespace]:
        self.candle_calls.append(instrument_id)
        # Настоящий API возвращает только свечи внутри [from_, to). Повторяем это,
        # чтобы честно проверить логику объединения диапазонов в кэше.
        for candle in self._candles.get(instrument_id, []):
            if from_ <= candle.time < to:
                yield candle


def bind_services(
    client: TinvestClient, services: FakeServices, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Подменяет client.connect так, чтобы он возвращал services вместо реального соединения."""

    @contextlib.contextmanager
    def _connect() -> Iterator[FakeServices]:
        yield services

    monkeypatch.setattr(client, "connect", _connect)
