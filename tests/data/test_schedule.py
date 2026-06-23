"""Модульные тесты проверки торгового дня MOEX: SDK подменен, сеть не используется."""

from __future__ import annotations

import contextlib
from collections.abc import Iterator
from datetime import UTC, date, datetime
from types import SimpleNamespace

import pytest

from backend.data.tinvest.client import TinvestClient, TinvestConfig
from backend.data.tinvest.schedule import ScheduleClient


def _day(d: date, *, is_trading: bool) -> SimpleNamespace:
    # SDK возвращает дату как UTC datetime в полночь.
    moment = datetime(d.year, d.month, d.day, tzinfo=UTC)
    return SimpleNamespace(date=moment, is_trading_day=is_trading)


def _bind(
    client: TinvestClient, days: list[SimpleNamespace], monkeypatch: pytest.MonkeyPatch
) -> None:
    response = SimpleNamespace(exchanges=[SimpleNamespace(exchange="MOEX", days=days)])
    services = SimpleNamespace(
        instruments=SimpleNamespace(trading_schedules=lambda _request: response)
    )

    @contextlib.contextmanager
    def _connect() -> Iterator[SimpleNamespace]:
        yield services

    monkeypatch.setattr(client, "connect", _connect)


def _client() -> TinvestClient:
    return TinvestClient(TinvestConfig(token="test-token"))


def test_trading_day_true(monkeypatch: pytest.MonkeyPatch) -> None:
    client = _client()
    _bind(client, [_day(date(2024, 1, 9), is_trading=True)], monkeypatch)
    assert ScheduleClient(client).is_trading_day(date(2024, 1, 9)) is True


def test_holiday_false(monkeypatch: pytest.MonkeyPatch) -> None:
    client = _client()
    _bind(client, [_day(date(2024, 1, 1), is_trading=False)], monkeypatch)
    assert ScheduleClient(client).is_trading_day(date(2024, 1, 1)) is False


def test_day_absent_from_response_is_false(monkeypatch: pytest.MonkeyPatch) -> None:
    client = _client()
    _bind(client, [], monkeypatch)  # брокер ничего не вернул по этому дню
    assert ScheduleClient(client).is_trading_day(date(2024, 1, 9)) is False
