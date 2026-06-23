"""Endpoint каталога: публичные справочные материалы для шаблонов редактора."""

from __future__ import annotations

from fastapi.testclient import TestClient

from backend.catalog import get_catalog


def test_catalog_is_public_and_complete(client: TestClient) -> None:
    resp = client.get("/api/catalog")  # без заголовка авторизации
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert len(body) == len(get_catalog())
    sample = body[0]
    assert sample["formula"] and sample["category"] and sample["slug"]
    assert sample["name"]["ru"] and sample["name"]["en"]
    assert sample["description"]["ru"] and sample["description"]["en"]
