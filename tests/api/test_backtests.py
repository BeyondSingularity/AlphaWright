"""Путь бэктеста: полный запуск на синтетических данных, сохранение и чтение двух форм ответа.

Загрузчик рыночных данных заменяется на :class:`FakeLoader`, поэтому выполняется
весь вычислительный стек: компиляция -> вычисление -> бэктест -> сохранение, без
сети и настоящего токена. Сам стык расшифровки токена покрыт в ``test_loader_dep.py``.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date, timedelta

import grpc
import pytest
from fastapi.testclient import TestClient
from t_tech.invest import RequestError

from backend.api.deps import get_market_data_loader
from backend.api.main import app
from backend.data.market_data import MarketData
from tests.api.util import FakeLoader, make_market_data, register_and_login

_RUN = {
    "universe": "top10_moex",
    "start": "2022-01-03",
    "end": "2022-01-12",
}


@pytest.fixture
def synthetic_loader() -> Iterator[None]:
    """Устанавливает синтетический загрузчик данных на время одного теста."""
    app.dependency_overrides[get_market_data_loader] = lambda: FakeLoader(make_market_data())
    yield
    app.dependency_overrides.pop(get_market_data_loader, None)


def _with_token(client: TestClient, email: str = "bt@example.com") -> dict[str, str]:
    headers = register_and_login(client, email)
    client.post("/api/auth/me/tinvest-token", json={"token": "t"}, headers=headers)
    return headers


def test_run_persists_and_returns_summary(client: TestClient, synthetic_loader: None) -> None:
    headers = _with_token(client)
    resp = client.post(
        "/api/backtests",
        json={"formula": "rank(close - delay(close, 1))", **_RUN},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert "sharpe" in body["metrics"]
    assert "history" not in body  # summary is light


def test_detail_carries_full_history(client: TestClient, synthetic_loader: None) -> None:
    headers = _with_token(client)
    created = client.post(
        "/api/backtests", json={"formula": "rank(close)", **_RUN}, headers=headers
    ).json()
    detail = client.get(f"/api/backtests/{created['id']}", headers=headers)
    assert detail.status_code == 200
    history = detail.json()["history"]
    assert len(history["equity"]) == 8  # T из make_market_data
    assert len(history["weights"]) == 8 and len(history["weights"][0]) == 3  # T×N
    assert (
        "gross_returns" not in history and "net_returns" not in history
    )  # убраны как выводимые данные


def test_run_from_saved_alpha_id(client: TestClient, synthetic_loader: None) -> None:
    headers = _with_token(client)
    alpha = client.post(
        "/api/alphas", json={"name": "saved", "formula": "rank(close)"}, headers=headers
    ).json()
    resp = client.post("/api/backtests", json={"alpha_id": alpha["id"], **_RUN}, headers=headers)
    assert resp.status_code == 201
    assert resp.json()["alpha_id"] == alpha["id"]


def test_run_without_token_is_400(client: TestClient) -> None:
    # synthetic_loader не подключен: запускается настоящая зависимость и
    # обнаруживает отсутствие токена.
    headers = register_and_login(client, "notoken@example.com")
    resp = client.post("/api/backtests", json={"formula": "rank(close)", **_RUN}, headers=headers)
    assert resp.status_code == 400


def test_run_with_bad_formula_is_422(client: TestClient, synthetic_loader: None) -> None:
    headers = _with_token(client)
    resp = client.post(
        "/api/backtests", json={"formula": "close ? high : low", **_RUN}, headers=headers
    )
    assert resp.status_code == 422
    assert "line" in resp.json()


def test_run_requires_exactly_one_source(client: TestClient, synthetic_loader: None) -> None:
    headers = _with_token(client)
    both = client.post(
        "/api/backtests",
        json={"formula": "rank(close)", "alpha_id": 1, **_RUN},
        headers=headers,
    )
    assert both.status_code == 422  # валидатор "ровно один источник"
    neither = client.post("/api/backtests", json={**_RUN}, headers=headers)
    assert neither.status_code == 422


def test_run_with_unknown_universe_is_422(client: TestClient, synthetic_loader: None) -> None:
    headers = _with_token(client)
    resp = client.post(
        "/api/backtests",
        json={
            "formula": "rank(close)",
            "universe": "nope_moex",
            "start": "2022-01-03",
            "end": "2022-01-12",
        },
        headers=headers,
    )
    assert resp.status_code == 422


def test_run_rejects_future_end(client: TestClient, synthetic_loader: None) -> None:
    headers = _with_token(client, "future@example.com")
    future = (date.today() + timedelta(days=30)).isoformat()
    resp = client.post(
        "/api/backtests",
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


def test_delete_backtest(client: TestClient, synthetic_loader: None) -> None:
    headers = _with_token(client)
    created = client.post(
        "/api/backtests", json={"formula": "rank(close)", **_RUN}, headers=headers
    ).json()
    assert client.delete(f"/api/backtests/{created['id']}", headers=headers).status_code == 204
    assert client.get(f"/api/backtests/{created['id']}", headers=headers).status_code == 404


def test_cannot_delete_another_users_backtest(client: TestClient, synthetic_loader: None) -> None:
    a = _with_token(client, "owner2@example.com")
    created = client.post(
        "/api/backtests", json={"formula": "rank(close)", **_RUN}, headers=a
    ).json()
    b = register_and_login(client, "intruder2@example.com")
    assert client.delete(f"/api/backtests/{created['id']}", headers=b).status_code == 404


def test_cannot_read_another_users_backtest(client: TestClient, synthetic_loader: None) -> None:
    a = _with_token(client, "owner@example.com")
    created = client.post(
        "/api/backtests", json={"formula": "rank(close)", **_RUN}, headers=a
    ).json()
    b = register_and_login(client, "intruder@example.com")
    assert client.get(f"/api/backtests/{created['id']}", headers=b).status_code == 404


def test_backtest_endpoints_require_auth(client: TestClient) -> None:
    assert client.get("/api/backtests").status_code == 401


class _BrokerErrorLoader:
    """Загрузчик, у которого load() падает так, будто T-Invest отклонил запрос.
    Например, из-за отозванного токена или сбоя. Нужен для проверки обработчика
    RequestError на уровне приложения.
    """

    def __init__(self, code: grpc.StatusCode) -> None:
        self._code = code

    def load(self, universe: object, start: date, end: date) -> MarketData:
        raise RequestError(self._code, "broker error", None)


def test_backtest_with_revoked_token_is_400(client: TestClient) -> None:
    app.dependency_overrides[get_market_data_loader] = lambda: _BrokerErrorLoader(
        grpc.StatusCode.UNAUTHENTICATED
    )
    headers = _with_token(client)
    resp = client.post("/api/backtests", json={"formula": "rank(close)", **_RUN}, headers=headers)
    assert resp.status_code == 400


def test_backtest_broker_outage_is_502(client: TestClient) -> None:
    app.dependency_overrides[get_market_data_loader] = lambda: _BrokerErrorLoader(
        grpc.StatusCode.UNAVAILABLE
    )
    headers = _with_token(client)
    resp = client.post("/api/backtests", json={"formula": "rank(close)", **_RUN}, headers=headers)
    assert resp.status_code == 502
