"""Проверка работоспособности, служебный баннер и генерация OpenAPI."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_health_ok(client: TestClient) -> None:
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_root_banner(client: TestClient) -> None:
    resp = client.get("/")
    assert resp.status_code == 200
    assert resp.json()["service"] == "alphawright"


def test_openapi_generates(client: TestClient) -> None:
    resp = client.get("/openapi.json")
    assert resp.status_code == 200
    paths = resp.json()["paths"]
    # Документация содержит каждую группу ресурсов.
    for path in ("/api/auth/register", "/api/alphas", "/api/backtests", "/api/health"):
        assert path in paths
