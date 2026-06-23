"""Фикстуры тестов слоя данных; импортируемые заглушки находятся в ``helpers.py``."""

from __future__ import annotations

import pytest

from backend.data.tinvest.client import TinvestClient, TinvestConfig


@pytest.fixture
def client() -> TinvestClient:
    return TinvestClient(TinvestConfig(token="test-token"))
