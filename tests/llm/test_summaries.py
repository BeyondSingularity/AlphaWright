"""Две функции краткого описания: офлайн, SDK подменен.

Проверяется, что артефакт доходит до модели, текст возвращается без лишних пробелов,
а prompt для бэктеста содержит ограничения: объяснять, а не советовать, и не
переносить прошлые результаты на будущее.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import cast
from unittest.mock import Mock

from openai import OpenAI

from backend.llm.client import LlmClient
from backend.llm.summaries import summarize_alpha, summarize_metrics


def _client(content: str) -> tuple[LlmClient, Mock]:
    usage = SimpleNamespace(prompt_tokens=1, completion_tokens=1, total_tokens=2)
    response = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=content))], usage=usage
    )
    create = Mock(return_value=response)
    fake = Mock()
    fake.chat.completions.create = create
    client = LlmClient(
        model="m", api_key="k", base_url="http://x", openai_client=cast(OpenAI, fake)
    )
    return client, create


def test_summarize_alpha_uses_formula_and_forbids_advice() -> None:
    client, create = _client("This strategy favours recent winners.")
    out = summarize_alpha(client, "rank(close - delay(close, 1))", "en")
    assert out == "This strategy favours recent winners."
    messages = create.call_args.kwargs["messages"]
    assert "rank(close - delay(close, 1))" in messages[1]["content"]
    assert "advice" in messages[0]["content"].lower()


def test_summarize_alpha_strips_whitespace() -> None:
    client, _ = _client("  trimmed  \n")
    assert summarize_alpha(client, "close", "ru") == "trimmed"


def test_summarize_metrics_renders_metrics_and_guards() -> None:
    client, create = _client("Risk-adjusted returns were modest.")
    out = summarize_metrics(
        client, {"sharpe": 0.42, "ann_return": 0.12, "total_cost": 1234.0}, "ru", kind="backtest"
    )
    assert out == "Risk-adjusted returns were modest."
    messages = create.call_args.kwargs["messages"]
    assert "Sharpe ratio: 0.42" in messages[1]["content"]
    system = messages[0]["content"].lower()
    assert "advise" in system  # explain-not-advise
    assert "past" in system  # past-performance disclaimer


def test_summarize_metrics_kind_frames_the_rung() -> None:
    """Replay и бэктест читают одни и те же метрики, но prompt задает разный уровень."""
    client, create = _client("ok")
    summarize_metrics(client, {"sharpe": 0.42}, "en", kind="replay")
    replay_system = create.call_args.kwargs["messages"][0]["content"].lower()
    assert "whole lots" in replay_system  # рамка дискретного исполнения

    summarize_metrics(client, {"sharpe": 0.42}, "en", kind="backtest")
    backtest_system = create.call_args.kwargs["messages"][0]["content"].lower()
    assert "idealized" in backtest_system
