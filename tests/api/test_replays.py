"""Replay API: полный запуск на синтетических данных с подменой загрузчика и архива.
Тест проверяет сохранение результата и чтение двух форм ответа. Сеть и настоящий
токен не используются.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import replace
from datetime import date, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from backend.api.deps import get_market_data_loader, get_minute_archive
from backend.api.main import app
from tests.api.util import FakeLoader, FakeMinuteArchive, make_market_data, register_and_login

_RUN = {"universe": "top10_moex", "start": "2022-01-03", "end": "2022-01-12"}


@pytest.fixture
def synthetic_replay() -> Iterator[None]:
    md = make_market_data()
    app.dependency_overrides[get_market_data_loader] = lambda: FakeLoader(md)
    app.dependency_overrides[get_minute_archive] = lambda: FakeMinuteArchive(md)
    yield
    app.dependency_overrides.pop(get_market_data_loader, None)
    app.dependency_overrides.pop(get_minute_archive, None)


def test_run_persists_and_returns_summary(client: TestClient, synthetic_replay: None) -> None:
    headers = register_and_login(client, "rp@example.com")
    resp = client.post(
        "/api/replays", json={"formula": "rank(close - delay(close, 1))", **_RUN}, headers=headers
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert "sharpe" in body["metrics"]
    assert "history" not in body  # summary is light


def test_detail_carries_discrete_history(client: TestClient, synthetic_replay: None) -> None:
    headers = register_and_login(client, "rpd@example.com")
    created = client.post(
        "/api/replays", json={"formula": "rank(close)", **_RUN}, headers=headers
    ).json()
    detail = client.get(f"/api/replays/{created['id']}", headers=headers).json()
    history = detail["history"]
    assert len(history["equity"]) == 8  # T из make_market_data
    assert len(history["lots"]) == 8 and len(history["lots"][0]) == 3  # T×N целых лотов
    assert len(history["values"]) == 8 and len(history["values"][0]) == 3  # T×N рублей по активам
    assert len(history["cash"]) == 8  # дневной остаток денежных средств
    assert "net_returns" not in history and "trades" not in history  # не храним выводимые ряды


class _NonShortLoader(FakeLoader):
    """Помечает первый тестовый инструмент (AAA) как недоступный для коротких позиций."""

    def resolve(self, universe: Any) -> list[Any]:
        infos = super().resolve(universe)
        return [replace(infos[0], short_enabled=False), *infos[1:]]


def test_replay_runs_a_preset_with_a_non_shortable_name(client: TestClient) -> None:
    """Пресет выполняется целиком даже при наличии инструмента без доступного short.
    Replay моделирует короткую позицию самостоятельно; брокер в этом цикле не участвует.
    """
    md = make_market_data()
    app.dependency_overrides[get_market_data_loader] = lambda: _NonShortLoader(md)
    app.dependency_overrides[get_minute_archive] = lambda: FakeMinuteArchive(md)
    try:
        headers = register_and_login(client, "rpps@example.com")
        resp = client.post("/api/replays", json={"formula": "rank(close)", **_RUN}, headers=headers)
        assert resp.status_code == 201, resp.text  # пресет выполняется, short моделируется
    finally:
        app.dependency_overrides.pop(get_market_data_loader, None)
        app.dependency_overrides.pop(get_minute_archive, None)


def test_replay_rejects_a_non_shortable_custom_universe(client: TestClient) -> None:
    """Явный пользовательский список с тикером без доступного short отклоняется заранее (422)."""
    md = make_market_data()
    app.dependency_overrides[get_market_data_loader] = lambda: _NonShortLoader(md)
    app.dependency_overrides[get_minute_archive] = lambda: FakeMinuteArchive(md)
    try:
        headers = register_and_login(client, "rpns@example.com")
        run = {**_RUN, "universe": ["AAA", "BBB", "CCC"]}
        resp = client.post("/api/replays", json={"formula": "rank(close)", **run}, headers=headers)
        assert resp.status_code == 422
        assert "AAA" in resp.text  # в ошибке указан тикер без доступного short
    finally:
        app.dependency_overrides.pop(get_market_data_loader, None)
        app.dependency_overrides.pop(get_minute_archive, None)


def test_run_rejects_future_end(client: TestClient, synthetic_replay: None) -> None:
    headers = register_and_login(client, "rpf@example.com")
    future = (date.today() + timedelta(days=30)).isoformat()
    resp = client.post(
        "/api/replays",
        json={
            "formula": "rank(close)",
            "universe": "top10_moex",
            "start": "2022-01-03",
            "end": future,
        },
        headers=headers,
    )
    assert resp.status_code == 422
    assert "settled" in resp.text


def test_replay_endpoints_require_auth(client: TestClient) -> None:
    assert client.get("/api/replays").status_code == 401
    assert client.post("/api/replays/1/summary").status_code == 401
