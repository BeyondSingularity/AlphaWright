"""Общие фикстуры для тестов расширений.

``requires_network`` следует принятому в проекте соглашению "пропускать при
недоступности": так же API-тесты пропускаются без базы данных, а реальные
интеграционные тесты — без токена. Тест, которому нужен настоящий исходящий
сетевой запрос, объявляет эту фикстуру. Она один раз за сессию проверяет соединение
и при отсутствии сети **пропускает** тесты вместо падения. Поэтому `make check`
остается успешным даже без подключения к сети.
"""

from __future__ import annotations

import urllib.request
from collections.abc import Iterator

import pytest


@pytest.fixture(scope="session")
def requires_network() -> Iterator[None]:
    """Пропускает тест и остальные сетевые тесты этой сессии, если сеть недоступна."""
    try:
        with urllib.request.urlopen("https://example.com", timeout=5):
            pass
    except Exception as exc:  # noqa: BLE001 — любая ошибка означает "считать офлайн"
        pytest.skip(f"network unavailable: {exc}")
    yield
