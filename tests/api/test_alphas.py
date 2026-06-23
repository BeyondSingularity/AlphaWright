"""Тесты CRUD для альфа-факторов: проверка формул на границе API и изоляция пользователей."""

from __future__ import annotations

from fastapi.testclient import TestClient

from tests.api.util import register_and_login


def _create(client: TestClient, headers: dict[str, str], **kw: object) -> dict[str, object]:
    payload = {"name": "my alpha", "formula": "rank(close - delay(close, 1))", **kw}
    resp = client.post("/api/alphas", json=payload, headers=headers)
    assert resp.status_code == 201, resp.text
    created: dict[str, object] = resp.json()
    return created


def test_create_and_get(client: TestClient) -> None:
    headers = register_and_login(client)
    created = _create(client, headers)
    got = client.get(f"/api/alphas/{created['id']}", headers=headers)
    assert got.status_code == 200
    assert got.json()["formula"] == "rank(close - delay(close, 1))"


def test_create_invalid_formula_is_422_with_position(client: TestClient) -> None:
    headers = register_and_login(client)
    resp = client.post(
        "/api/alphas",
        json={"name": "bad", "formula": "close ? high : low"},  # условие не является булевым
        headers=headers,
    )
    assert resp.status_code == 422
    body = resp.json()
    assert "line" in body and "column" in body  # ошибка DSL содержит позицию
    assert "Boolean" in body["detail"]


def test_validate_endpoint_returns_type(client: TestClient) -> None:
    headers = register_and_login(client)
    resp = client.post("/api/alphas/validate", json={"formula": "close < open"}, headers=headers)
    assert resp.status_code == 200
    assert resp.json()["type"] == "Field<Boolean>"


def test_validate_endpoint_rejects_bad_formula(client: TestClient) -> None:
    headers = register_and_login(client)
    resp = client.post("/api/alphas/validate", json={"formula": "rank("}, headers=headers)
    assert resp.status_code == 422


def test_list_only_returns_own(client: TestClient) -> None:
    a = register_and_login(client, "a@example.com")
    b = register_and_login(client, "b@example.com")
    _create(client, a, name="a-alpha")
    rows_b = client.get("/api/alphas", headers=b)
    assert rows_b.status_code == 200
    assert rows_b.json() == []


def test_update_and_revalidate(client: TestClient) -> None:
    headers = register_and_login(client)
    created = _create(client, headers)
    ok = client.patch(
        f"/api/alphas/{created['id']}", json={"formula": "rank(close)"}, headers=headers
    )
    assert ok.status_code == 200
    assert ok.json()["formula"] == "rank(close)"

    bad = client.patch(
        f"/api/alphas/{created['id']}", json={"formula": "close ? high : low"}, headers=headers
    )
    assert bad.status_code == 422


def test_delete(client: TestClient) -> None:
    headers = register_and_login(client)
    created = _create(client, headers)
    assert client.delete(f"/api/alphas/{created['id']}", headers=headers).status_code == 204
    assert client.get(f"/api/alphas/{created['id']}", headers=headers).status_code == 404


def test_cannot_touch_another_users_alpha(client: TestClient) -> None:
    a = register_and_login(client, "owner@example.com")
    b = register_and_login(client, "intruder@example.com")
    created = _create(client, a)
    alpha_id = created["id"]
    # Возвращаем 404, а не 403, чтобы не раскрывать факт существования записи.
    assert client.get(f"/api/alphas/{alpha_id}", headers=b).status_code == 404
    assert client.patch(f"/api/alphas/{alpha_id}", json={"name": "x"}, headers=b).status_code == 404
    assert client.delete(f"/api/alphas/{alpha_id}", headers=b).status_code == 404


def test_alpha_endpoints_require_auth(client: TestClient) -> None:
    assert client.get("/api/alphas").status_code == 401
    assert client.post("/api/alphas", json={"name": "n", "formula": "close"}).status_code == 401
