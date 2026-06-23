"""Unit-тесты тонкого LLM-клиента: полностью офлайн, SDK замокан.

Следуют принятому в проекте соглашению: мокать SDK, не использовать сеть и настоящего
провайдера, чтобы тесты выполнялись в CI. Путь отключенного состояния вообще не
требует mock.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import cast
from unittest.mock import Mock

import pytest
from openai import OpenAI, OpenAIError

from backend.api.config import Settings
from backend.llm.client import LlmClient
from backend.llm.errors import LlmNotConfiguredError, LlmRequestError


def _response(
    content: str | None = "rank(close)",
    *,
    pt: int = 3,
    ct: int = 5,
    tt: int = 8,
    cost: float | None = None,
) -> SimpleNamespace:
    """Минимальная замена объекта ответа openai ChatCompletion."""
    usage = SimpleNamespace(prompt_tokens=pt, completion_tokens=ct, total_tokens=tt)
    if cost is not None:
        usage.cost = cost
    message = SimpleNamespace(content=content)
    return SimpleNamespace(choices=[SimpleNamespace(message=message)], usage=usage)


def _fake_openai(*, response: object = None, error: Exception | None = None) -> tuple[OpenAI, Mock]:
    """Fake OpenAI-клиент: возвращает его, приведенным к реальному типу, и mock create."""
    create = Mock()
    if error is not None:
        create.side_effect = error
    else:
        create.return_value = response
    fake = Mock()
    fake.chat.completions.create = create
    return cast(OpenAI, fake), create


def test_not_configured_without_key() -> None:
    client = LlmClient(model="some-model", api_key="", base_url="http://x")
    assert client.configured is False
    with pytest.raises(LlmNotConfiguredError):
        client.complete("sys", "user")


def test_not_configured_without_model() -> None:
    client = LlmClient(model="", api_key="key", base_url="http://x")
    assert client.configured is False
    with pytest.raises(LlmNotConfiguredError):
        client.complete("sys", "user")


def test_complete_parses_text_and_usage() -> None:
    fake, create = _fake_openai(response=_response("rank(close)", pt=10, ct=4, tt=14))
    client = LlmClient(model="m", api_key="k", base_url="http://x", openai_client=fake)

    result = client.complete("system prompt", "user prompt")

    assert result.text == "rank(close)"
    assert result.usage.prompt_tokens == 10
    assert result.usage.completion_tokens == 4
    assert result.usage.total_tokens == 14
    assert result.usage.cost_usd is None

    create.assert_called_once()
    kwargs = create.call_args.kwargs
    assert kwargs["model"] == "m"
    assert [m["role"] for m in kwargs["messages"]] == ["system", "user"]
    assert kwargs["messages"][0]["content"] == "system prompt"
    assert kwargs["messages"][1]["content"] == "user prompt"


def test_complete_reads_provider_cost_when_present() -> None:
    fake, _ = _fake_openai(response=_response("x", cost=0.0012))
    client = LlmClient(model="m", api_key="k", base_url="http://x", openai_client=fake)
    assert client.complete("s", "u").usage.cost_usd == pytest.approx(0.0012)


def test_complete_handles_null_content() -> None:
    fake, _ = _fake_openai(response=_response(None))
    client = LlmClient(model="m", api_key="k", base_url="http://x", openai_client=fake)
    assert client.complete("s", "u").text == ""


def test_provider_failure_is_wrapped() -> None:
    fake, _ = _fake_openai(error=OpenAIError("boom"))
    client = LlmClient(model="m", api_key="k", base_url="http://x", openai_client=fake)
    with pytest.raises(LlmRequestError):
        client.complete("s", "u")


def test_from_settings_maps_fields() -> None:
    settings = Settings(llm_api_key="k", llm_model="m", llm_base_url="http://router")
    client = LlmClient.from_settings(settings)
    assert client.configured is True
