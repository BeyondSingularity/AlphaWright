"""Публичный обработчик возможностей сервера (/api/meta): не требует аутентификации и
отражает настройки.

Заменяет прежний /api/llm/status: поле ``llm_enabled`` показывает, настроен ли LLM.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import cast
from unittest.mock import Mock

from fastapi.testclient import TestClient
from openai import OpenAI

from backend.api.config import get_settings
from backend.api.deps import get_llm_client
from backend.api.main import app
from backend.llm.client import LlmClient


def _use_llm(*, configured: bool) -> None:
    client = LlmClient(
        model="m" if configured else "",
        api_key="k" if configured else "",
        base_url="http://x",
        openai_client=cast(OpenAI, Mock()),
    )
    app.dependency_overrides[get_llm_client] = lambda: client


def test_meta_is_public_and_reflects_settings(client: TestClient) -> None:
    _use_llm(configured=False)
    resp = client.get("/api/meta")  # без заголовка авторизации
    assert resp.status_code == 200, resp.text
    body = resp.json()
    settings = get_settings()
    assert body["registration_open"] == settings.registration_open
    assert body["plugins_tier"] == settings.plugins.value
    assert body["llm_enabled"] is False


def test_meta_reports_llm_enabled(client: TestClient) -> None:
    _use_llm(configured=True)
    assert client.get("/api/meta").json()["llm_enabled"] is True


def test_meta_tracks_registration_open(
    client: TestClient, settings_env: Callable[..., None]
) -> None:
    settings_env(
        REGISTRATION_OPEN="false"
    )  # уровень расширений по умолчанию, инвариант не нарушается
    _use_llm(configured=False)
    assert client.get("/api/meta").json()["registration_open"] is False
