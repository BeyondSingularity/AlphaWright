"""
API библиотек: проверка уровней расширений, инвариант регистрации,
совместный доступ и использование в формулах.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator

import httpx
import pytest
from fastapi.testclient import TestClient

from backend.api.deps import get_market_data_loader
from backend.api.main import app
from backend.plugins.demo import ALTDATA, INDICATORS, STATS, DemoLibrary
from tests.api.util import FakeLoader, make_market_data, register_and_login

_RUN = {"universe": "top10_moex", "start": "2022-01-03", "end": "2022-01-12"}

# Синтетический источник данных без сетевых запросов, чтобы путь data можно было проверить офлайн.
_SYNTH_DATA_LIB = {
    "manifest": {"name": "feed", "kind": "data", "members": [{"name": "noise", "entry": "noise"}]},
    "payload": (
        "import numpy as np\n"
        "def noise(ticker, ts):\n"
        "    return float(sum(ord(c) for c in ticker)) + np.arange(len(ts), dtype=float)\n"
    ),
    "visibility": "private",
}

# Оператор, падающий во время выполнения, для проверки пути PluginExecutionError -> 400.
_BOOM_OP_LIB = {
    "manifest": {
        "name": "bad",
        "kind": "operator",
        "members": [{"name": "boom", "params": ["field"], "result": "field", "entry": "boom"}],
    },
    "payload": "def boom(x):\n    raise ValueError('boom')\n",
    "visibility": "private",
}


@pytest.fixture
def synthetic_loader() -> Iterator[None]:
    app.dependency_overrides[get_market_data_loader] = lambda: FakeLoader(make_market_data())
    yield
    app.dependency_overrides.pop(get_market_data_loader, None)


def _post_lib(
    client: TestClient, headers: dict[str, str], demo: DemoLibrary, visibility: str = "private"
) -> httpx.Response:
    body = {"manifest": demo.manifest, "payload": demo.payload, "visibility": visibility}
    resp: httpx.Response = client.post("/api/libraries", json=body, headers=headers)
    return resp


# --- ограничения по уровню расширений ---------------------------------------
def test_alias_creatable_at_default_tier(client: TestClient) -> None:
    headers = register_and_login(client)
    resp = _post_lib(client, headers, STATS)
    assert resp.status_code == 201, resp.text
    assert resp.json()["kind"] == "alias" and "zscore" in resp.json()["members"]


def test_operator_rejected_at_aliases_tier(client: TestClient) -> None:
    headers = register_and_login(client)
    resp = _post_lib(client, headers, INDICATORS)
    assert resp.status_code == 403
    assert "disabled" in resp.json()["detail"]


def test_plugins_off_rejects_creation(
    client: TestClient, settings_env: Callable[..., None]
) -> None:
    headers = register_and_login(client)
    settings_env(PLUGINS="off")
    resp = _post_lib(client, headers, STATS)
    assert resp.status_code == 403


def test_data_rejected_below_data_tier(
    client: TestClient, settings_env: Callable[..., None]
) -> None:
    headers = register_and_login(client)  # зарегистрирован, пока регистрация открыта
    settings_env(PLUGINS="operators", REGISTRATION_OPEN="false")
    resp = _post_lib(client, headers, ALTDATA)
    assert resp.status_code == 403


# --- инвариант регистрации ---------------------------------------------------
def test_registration_closed_returns_403(
    client: TestClient, settings_env: Callable[..., None]
) -> None:
    settings_env(REGISTRATION_OPEN="false")
    resp = client.post(
        "/api/auth/register",
        json={"username": "late", "email": "late@example.com", "password": "password123"},
    )
    assert resp.status_code == 403


# --- CRUD и уникальность -----------------------------------------------------
def test_list_get_delete(client: TestClient) -> None:
    headers = register_and_login(client)
    created = _post_lib(client, headers, STATS).json()
    assert len(client.get("/api/libraries", headers=headers).json()) == 1

    detail = client.get(f"/api/libraries/{created['id']}", headers=headers)
    assert detail.status_code == 200 and detail.json()["payload"] == STATS.payload

    assert client.delete(f"/api/libraries/{created['id']}", headers=headers).status_code == 204
    assert client.get("/api/libraries", headers=headers).json() == []


def test_duplicate_name_conflicts(client: TestClient) -> None:
    headers = register_and_login(client)
    assert _post_lib(client, headers, STATS).status_code == 201
    assert _post_lib(client, headers, STATS).status_code == 409


# --- совместный доступ и контроль доступа -----------------------------------
def test_private_library_invisible_to_others(client: TestClient) -> None:
    alice = register_and_login(client, "alice@example.com")
    created = _post_lib(client, alice, STATS, visibility="private").json()
    bob = register_and_login(client, "bob@example.com")

    # bob не может получить приватную библиотеку alice и не может сослаться на нее в формуле
    assert client.get(f"/api/libraries/{created['id']}", headers=bob).status_code == 404
    bad = client.post(
        "/api/alphas/validate", json={"formula": "alice::stats::zscore(close, 5)"}, headers=bob
    )
    assert bad.status_code == 422


def test_cannot_mutate_others_library(client: TestClient) -> None:
    alice = register_and_login(client, "alice@example.com")
    created = _post_lib(client, alice, STATS, visibility="shared").json()
    bob = register_and_login(client, "bob@example.com")
    # Даже общую библиотеку может изменять или удалять только владелец: 404, а не 403.
    assert client.delete(f"/api/libraries/{created['id']}", headers=bob).status_code == 404
    patch = client.patch(
        f"/api/libraries/{created['id']}", json={"visibility": "private"}, headers=bob
    )
    assert patch.status_code == 404


def test_shared_library_usable_by_others(client: TestClient) -> None:
    alice = register_and_login(client, "alice@example.com")
    created = _post_lib(client, alice, STATS, visibility="shared").json()
    bob = register_and_login(client, "bob@example.com")

    ok = client.post(
        "/api/alphas/validate", json={"formula": "alice::stats::zscore(close, 5)"}, headers=bob
    )
    assert ok.status_code == 200, ok.text
    assert ok.json()["type"] == "Field<Number>"

    # alice снова делает библиотеку приватной -> bob теряет доступ
    client.patch(f"/api/libraries/{created['id']}", json={"visibility": "private"}, headers=alice)
    again = client.post(
        "/api/alphas/validate", json={"formula": "alice::stats::zscore(close, 5)"}, headers=bob
    )
    assert again.status_code == 422


# --- end-to-end: формула с расширением проходит через бэктест ----------------
def test_alias_in_backtest(client: TestClient, synthetic_loader: None) -> None:
    headers = register_and_login(client, "bt@example.com")
    client.post("/api/auth/me/tinvest-token", json={"token": "t"}, headers=headers)
    assert _post_lib(client, headers, STATS).status_code == 201
    resp = client.post(
        "/api/backtests", json={"formula": "stats::zscore(close, 4)", **_RUN}, headers=headers
    )
    assert resp.status_code == 201, resp.text
    assert "sharpe" in resp.json()["metrics"]


def test_operator_in_backtest_at_operators_tier(
    client: TestClient, synthetic_loader: None, settings_env: Callable[..., None]
) -> None:
    headers = register_and_login(client, "op@example.com")  # registered while open
    client.post("/api/auth/me/tinvest-token", json={"token": "t"}, headers=headers)
    settings_env(PLUGINS="operators", REGISTRATION_OPEN="false")
    assert _post_lib(client, headers, INDICATORS).status_code == 201
    resp = client.post(
        "/api/backtests", json={"formula": "indicators::ema(close, 3)", **_RUN}, headers=headers
    )
    assert resp.status_code == 201, resp.text
    assert "sharpe" in resp.json()["metrics"]


def test_data_source_in_backtest_at_data_tier(
    client: TestClient, synthetic_loader: None, settings_env: Callable[..., None]
) -> None:
    headers = register_and_login(client, "data@example.com")
    client.post("/api/auth/me/tinvest-token", json={"token": "t"}, headers=headers)
    settings_env(PLUGINS="data", REGISTRATION_OPEN="false")
    assert client.post("/api/libraries", json=_SYNTH_DATA_LIB, headers=headers).status_code == 201
    resp = client.post(
        "/api/backtests", json={"formula": "rank(feed::noise)", **_RUN}, headers=headers
    )
    assert resp.status_code == 201, resp.text
    assert "sharpe" in resp.json()["metrics"]


def test_operator_runtime_failure_returns_400(
    client: TestClient, synthetic_loader: None, settings_env: Callable[..., None]
) -> None:
    headers = register_and_login(client, "boom@example.com")
    client.post("/api/auth/me/tinvest-token", json={"token": "t"}, headers=headers)
    settings_env(PLUGINS="operators", REGISTRATION_OPEN="false")
    assert client.post("/api/libraries", json=_BOOM_OP_LIB, headers=headers).status_code == 201
    resp = client.post(
        "/api/backtests", json={"formula": "bad::boom(close)", **_RUN}, headers=headers
    )
    assert resp.status_code == 400, resp.text  # PluginExecutionError -> 400, а не 500
