"""Интеграционный тест реальной проверки T-Invest токена в API.

Тест пропускается, если ``TINVEST_TOKEN`` не задан, поэтому CI и локальные запуски
без сети не обращаются к внешнему API. Он подтверждает, что функция проверки
принимает настоящий валидный токен: вызов ``users.get_info`` является корректным
способом валидации, а реальный токен проходит проверку. Сценарий отказа проверяется
офлайн с помощью имитации в ``test_auth.py``.

    TINVEST_TOKEN=... uv run pytest tests/api/test_integration.py -v
"""

from __future__ import annotations

import os

import pytest

from backend.api.deps import verify_tinvest_token

pytestmark = pytest.mark.skipif(
    not os.environ.get("TINVEST_TOKEN"),
    reason="set TINVEST_TOKEN to run the live T-Invest token-verify test",
)


def test_verify_accepts_a_valid_token() -> None:
    # Не должно быть исключения: настоящий токен проходит проверку у брокера.
    verify_tinvest_token(os.environ["TINVEST_TOKEN"])
