"""Переводчик NL→DSL: цикл validate→repair, полностью офлайн, SDK подменен.

Проверяется, что формализация ограничивает модель: возвращается только формула,
которую принимают наш парсер и механизм проверки типов. Некорректная формула
исправляется после передачи DslError обратно в модель либо завершается понятной
ошибкой.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import cast
from unittest.mock import Mock

import pytest
from openai import OpenAI

from backend.llm.client import LlmClient
from backend.llm.translator import TranslationError, translate


def _response(content: str) -> SimpleNamespace:
    usage = SimpleNamespace(prompt_tokens=1, completion_tokens=1, total_tokens=2)
    message = SimpleNamespace(content=content)
    return SimpleNamespace(choices=[SimpleNamespace(message=message)], usage=usage)


def _client(*contents: str) -> tuple[LlmClient, Mock]:
    """LlmClient, чей провайдер возвращает ``contents`` по порядку: по одному ответу на попытку."""
    create = Mock()
    create.side_effect = [_response(c) for c in contents]
    fake = Mock()
    fake.chat.completions.create = create
    client = LlmClient(
        model="m", api_key="k", base_url="http://x", openai_client=cast(OpenAI, fake)
    )
    return client, create


def test_success_first_try() -> None:
    client, create = _client("rank(close - delay(close, 1))")
    result = translate(client, "rank stocks by 1-day change")
    assert result.formula == "rank(close - delay(close, 1))"
    assert result.dsl_type == "Field<Number>"
    assert result.attempts == 1
    create.assert_called_once()


def test_strips_code_fences() -> None:
    client, _ = _client("```\nrank(close)\n```")
    assert translate(client, "rank by close").formula == "rank(close)"


def test_repairs_invalid_then_valid() -> None:
    client, create = _client(
        "rank(", "rank(close)"
    )  # первая формула не разбирается, вторая корректна
    result = translate(client, "rank stocks by close")
    assert result.formula == "rank(close)"
    assert result.attempts == 2
    # в repair-вызов передаются предыдущая попытка и ее ошибка
    repair_msg = create.call_args_list[1].kwargs["messages"][1]["content"]
    assert "rank(" in repair_msg
    assert "failed validation" in repair_msg


def test_gives_up_after_repair_budget() -> None:
    client, create = _client(
        "rank(", "still(bad", "nope("
    )  # 1 попытка + 2 исправления, все невалидны
    with pytest.raises(TranslationError) as excinfo:
        translate(client, "something", max_repairs=2)
    assert excinfo.value.attempts == 3
    assert excinfo.value.last_error  # содержит последнюю ошибку DSL
    assert create.call_count == 3


def test_type_check_failure_is_repaired_too() -> None:
    # первая формула разбирается, но некорректно типизирована:
    # условие тернарного оператора не Boolean;
    # вторая формула корректна
    client, _ = _client("close ? high : low", "rank(close)")
    assert translate(client, "pick high or low").formula == "rank(close)"
