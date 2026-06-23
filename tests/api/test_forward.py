"""API forward-тестов: запуск, остановка, список, история и проверка shortable-инструментов.

Загрузчик рыночных данных (``resolve``) и клиент sandbox заменяются заглушками,
поэтому сценарий запуска и остановки выполняется без сетевых запросов и настоящих токенов.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from backend.api.deps import (
    get_market_data_loader,
    get_sandbox_client,
    get_sandbox_token_verifier,
)
from backend.api.main import app
from backend.data.tinvest.instruments import InstrumentInfo
from tests.api.util import register_and_login


def _info(ticker: str, *, short: bool = True) -> InstrumentInfo:
    return InstrumentInfo(
        figi=f"figi-{ticker}",
        uid=f"uid-{ticker}",
        ticker=ticker,
        name=ticker,
        currency="rub",
        lot=1,
        sector="financial",
        issue_size=1_000,
        short_enabled=short,
    )


class _Loader:
    def __init__(self, infos: list[InstrumentInfo]) -> None:
        self._infos = infos

    def resolve(self, _universe: Any) -> list[InstrumentInfo]:
        return self._infos


class _Sandbox:
    def __init__(self) -> None:
        self.opened: list[str | None] = []
        self.paid: list[tuple[str, float]] = []
        self.closed: list[str] = []

    def open_account(self, name: str | None = None) -> str:
        self.opened.append(name)
        return "acc-1"

    def pay_in(self, account_id: str, amount: float) -> None:
        self.paid.append((account_id, amount))

    def close_account(self, account_id: str) -> None:
        self.closed.append(account_id)


@pytest.fixture
def fakes() -> Iterator[_Sandbox]:
    """Устанавливает загрузчик из трех short-enabled инструментов и fake sandbox."""
    sandbox = _Sandbox()
    loader = _Loader([_info("SBER"), _info("GAZP"), _info("LKOH")])
    app.dependency_overrides[get_market_data_loader] = lambda: loader
    app.dependency_overrides[get_sandbox_client] = lambda: sandbox
    app.dependency_overrides[get_sandbox_token_verifier] = lambda: lambda _t: None
    yield sandbox
    for dep in (get_market_data_loader, get_sandbox_client, get_sandbox_token_verifier):
        app.dependency_overrides.pop(dep, None)


def test_start_opens_funds_freezes_and_runs(client: TestClient, fakes: _Sandbox) -> None:
    headers = register_and_login(client, "fwd@example.com")
    resp = client.post(
        "/api/forward",
        json={"formula": "rank(close)", "universe": "top10_moex", "params": {"capital": 500_000}},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["is_running"] is True
    assert body["universe"] == [
        "SBER",
        "GAZP",
        "LKOH",
    ]  # зафиксировано как список найденных тикеров
    assert fakes.opened and fakes.paid == [("acc-1", 500_000.0)]  # счет открыт и пополнен


def test_start_rejects_universe_with_non_shortable_name(client: TestClient) -> None:
    sandbox = _Sandbox()
    loader = _Loader([_info("SBER"), _info("ILLIQ", short=False)])
    app.dependency_overrides[get_market_data_loader] = lambda: loader
    app.dependency_overrides[get_sandbox_client] = lambda: sandbox
    try:
        headers = register_and_login(client, "noshort@example.com")
        resp = client.post(
            "/api/forward",
            json={"formula": "rank(close)", "universe": ["SBER", "ILLIQ"]},
            headers=headers,
        )
        assert resp.status_code == 422
        assert "ILLIQ" in resp.text
        assert sandbox.opened == []  # отказ до открытия счета
    finally:
        app.dependency_overrides.pop(get_market_data_loader, None)
        app.dependency_overrides.pop(get_sandbox_client, None)


def test_start_without_sandbox_token_is_400(client: TestClient) -> None:
    # Подменен только загрузчик; настоящий get_sandbox_client запускается и
    # обнаруживает отсутствие токена.
    loader = _Loader([_info("SBER")])
    app.dependency_overrides[get_market_data_loader] = lambda: loader
    try:
        headers = register_and_login(client, "notok@example.com")
        resp = client.post(
            "/api/forward", json={"formula": "rank(close)", "universe": ["SBER"]}, headers=headers
        )
        assert resp.status_code == 400
    finally:
        app.dependency_overrides.pop(get_market_data_loader, None)


def test_stop_pauses_without_closing_then_resume(client: TestClient, fakes: _Sandbox) -> None:
    headers = register_and_login(client, "stop@example.com")
    created = client.post(
        "/api/forward", json={"formula": "rank(close)", "universe": "top10_moex"}, headers=headers
    ).json()
    paused = client.post(f"/api/forward/{created['id']}/stop", headers=headers)
    assert paused.status_code == 200
    assert paused.json()["is_running"] is False
    assert fakes.closed == []  # paused, not closed — so it can resume
    resumed = client.post(f"/api/forward/{created['id']}/resume", headers=headers)
    assert resumed.status_code == 200
    assert resumed.json()["is_running"] is True


def test_delete_closes_the_sandbox_account(client: TestClient, fakes: _Sandbox) -> None:
    headers = register_and_login(client, "del@example.com")
    created = client.post(
        "/api/forward", json={"formula": "rank(close)", "universe": "top10_moex"}, headers=headers
    ).json()
    assert client.delete(f"/api/forward/{created['id']}", headers=headers).status_code == 204
    assert fakes.closed == ["acc-1"]
    assert client.get(f"/api/forward/{created['id']}", headers=headers).status_code == 404


def test_list_and_empty_history(client: TestClient, fakes: _Sandbox) -> None:
    headers = register_and_login(client, "list@example.com")
    created = client.post(
        "/api/forward", json={"formula": "rank(close)", "universe": "top10_moex"}, headers=headers
    ).json()
    assert len(client.get("/api/forward", headers=headers).json()) == 1
    assert client.get(f"/api/forward/{created['id']}/history", headers=headers).json() == []


def test_set_sandbox_token(client: TestClient, fakes: _Sandbox) -> None:
    headers = register_and_login(client, "tok@example.com")
    resp = client.post("/api/auth/me/sandbox-token", json={"token": "s"}, headers=headers)
    assert resp.status_code == 200
    assert resp.json()["has_sandbox_token"] is True


def test_forward_requires_auth(client: TestClient) -> None:
    assert client.get("/api/forward").status_code == 401
