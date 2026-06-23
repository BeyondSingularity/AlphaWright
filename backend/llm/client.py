"""Минималистичный LLM-клиент: один синхронный запрос к модели и ничего лишнего.

Это единая переиспользуемая точка подключения для всех вспомогательных функций
этапа 7: перевода естественного языка в DSL, описаний альф и сводок по бэктесту.
Клиент намеренно небольшой: один вызов ``complete(system, user) -> Completion``
через совместимый с OpenAI API endpoint, по умолчанию OpenRouter.

В клиенте нет истории диалога и потоковой передачи ответа: каждый сценарий
использует один завершенный запрос, что соответствует синхронной архитектуре
проекта. Это не универсальный LLM-фреймворк, а ровно тот слой, который нужен для
трех текущих сценариев.

LLM не является обязательной частью расчетной логики: если ключ или модель не
настроены, клиент считается ненастроенным, а вызывающий код корректно отключает
LLM-функции вместо аварийного завершения.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from openai import OpenAI, OpenAIError
from openai.types import CompletionUsage
from openai.types.chat import (
    ChatCompletionMessageParam,
    ChatCompletionSystemMessageParam,
    ChatCompletionUserMessageParam,
)

from backend.api.config import Settings
from backend.llm.errors import LlmNotConfiguredError, LlmRequestError

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Usage:
    """Использование токенов для одного ответа модели.

    Эти данные используются как основа для таблицы стоимости в бенчмарке.

    ``cost_usd`` заполняется только в том случае, если провайдер возвращает стоимость
    запроса. Например, OpenRouter может добавить поле ``cost`` в usage. Если стоимость
    не передана, значение остается ``None``; тогда она рассчитывается позже по числу
    токенов и цене выбранной модели на момент бенчмарка.
    """

    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    cost_usd: float | None


@dataclass(frozen=True)
class Completion:
    """Один завершенный ответ модели: текст и информация об использованных токенах."""

    text: str
    usage: Usage


class LlmClient:
    """Синхронный клиент одной задачи для endpoint, совместимого с OpenAI API.

    ``openai_client`` используется как точка подстановки в тестах: можно передать
    фиктивный клиент с методом ``chat.completions.create``, чтобы модульные тесты
    не обращались к сети и реальному SDK. В рабочем режиме клиент создается лениво
    из настроенных ключа и base URL.
    """

    def __init__(
        self,
        *,
        model: str,
        api_key: str,
        base_url: str,
        openai_client: OpenAI | None = None,
    ) -> None:
        self._model = model
        self._api_key = api_key
        self._base_url = base_url
        self._openai = openai_client

    @classmethod
    def from_settings(cls, settings: Settings) -> LlmClient:
        """Создать клиент из настроек приложения: API-ключа, base URL и модели."""
        return cls(
            model=settings.llm_model,
            api_key=settings.llm_api_key,
            base_url=settings.llm_base_url,
        )

    @property
    def configured(self) -> bool:
        """True, только если заданы и API-ключ, и модель."""
        return bool(self._api_key) and bool(self._model)

    def complete(self, system: str, user: str) -> Completion:
        """Выполнить один запрос к модели.

        Выбрасывает исключение, если клиент не настроен или провайдер вернул ошибку.
        """
        if not self.configured:
            raise LlmNotConfiguredError(
                "LLM is not configured — set LLM_API_KEY and LLM_MODEL to enable it"
            )
        messages: list[ChatCompletionMessageParam] = [
            ChatCompletionSystemMessageParam(role="system", content=system),
            ChatCompletionUserMessageParam(role="user", content=user),
        ]
        try:
            response = self._client().chat.completions.create(model=self._model, messages=messages)
        except OpenAIError as exc:
            raise LlmRequestError(str(exc)) from exc

        text = response.choices[0].message.content or ""
        usage = _usage_from(response.usage)
        logger.info(
            "llm complete: model=%s prompt_tokens=%d completion_tokens=%d",
            self._model,
            usage.prompt_tokens,
            usage.completion_tokens,
        )
        return Completion(text=text, usage=usage)

    def _client(self) -> OpenAI:
        if self._openai is None:
            self._openai = OpenAI(api_key=self._api_key, base_url=self._base_url)
        return self._openai


def _usage_from(usage: CompletionUsage | None) -> Usage:
    """Извлечь из ответа число токенов и, если есть, стоимость, переданную провайдером."""
    if usage is None:
        return Usage(0, 0, 0, None)
    cost_raw = getattr(usage, "cost", None)
    return Usage(
        prompt_tokens=usage.prompt_tokens,
        completion_tokens=usage.completion_tokens,
        total_tokens=usage.total_tokens,
        cost_usd=float(cost_raw) if cost_raw is not None else None,
    )
