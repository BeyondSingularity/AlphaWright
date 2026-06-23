"""Перевод NL → DSL: сначала запрашиваем модель, затем проверяем ответ формальными средствами.

Результат модели считается недоверенным. Он выходит за пределы этого модуля только
если собственный парсер и проверка типов принимают формулу. Если перевод некорректен,
модели передается позиционированная ошибка ``DslError`` и запрашивается исправление —
не более ``max_repairs`` раз.

Каждая попытка является новым отдельным запросом к модели: клиент не хранит историю,
поэтому запрос, неудачная формула и ошибка заново собираются в одно сообщение.
Благодаря этому минималистичный клиент остается без состояния диалога.

Если после всех попыток формула не проходит проверку, выбрасывается
:class:`TranslationError`, а вызывающий код показывает понятное сообщение.
Некорректная формула не попадает к пользователю. Используются только встроенные
элементы языка (``EMPTY_SCOPE``).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from backend.dsl import EMPTY_SCOPE, DslError, Scope, type_of
from backend.llm.client import LlmClient, Usage
from backend.llm.errors import LlmError
from backend.llm.prompts import build_translate_system_prompt


class TranslationError(LlmError):
    """Модель не смогла получить корректную формулу в пределах лимита исправлений."""

    def __init__(self, message: str, *, attempts: int, last_error: str) -> None:
        super().__init__(message)
        self.attempts = attempts
        self.last_error = last_error


@dataclass(frozen=True)
class Translation:
    """Успешный результат NL→DSL: проверенная формула, ее тип и расход токенов.

    ``usage`` содержит суммарное использование токенов по всем попыткам. Эти данные
    используются как основа для таблицы стоимости в бенчмарке. Формат совпадает
    с :class:`Usage`, который клиент возвращает для одного запроса.
    """

    formula: str
    dsl_type: str
    attempts: int
    usage: Usage = field(default_factory=lambda: Usage(0, 0, 0, None))


def translate(
    client: LlmClient,
    prompt: str,
    *,
    max_repairs: int = 2,
    scope: Scope = EMPTY_SCOPE,
) -> Translation:
    """Перевести ``prompt`` в проверенную DSL-формулу, выполняя до ``max_repairs`` исправлений."""
    system = build_translate_system_prompt()
    user = _initial_message(prompt)
    attempts = max_repairs + 1  # одна начальная попытка плюс исправления
    last_error = ""
    prompt_tokens = completion_tokens = total_tokens = 0
    cost_usd: float | None = None
    for attempt in range(1, attempts + 1):
        completion = client.complete(system, user)
        prompt_tokens += completion.usage.prompt_tokens
        completion_tokens += completion.usage.completion_tokens
        total_tokens += completion.usage.total_tokens
        if completion.usage.cost_usd is not None:
            cost_usd = (cost_usd or 0.0) + completion.usage.cost_usd
        formula = _extract_formula(completion.text)
        try:
            dsl_type = type_of(formula, scope)
        except DslError as exc:
            last_error = str(exc)
            user = _repair_message(prompt, formula, last_error)
            continue
        return Translation(
            formula=formula,
            dsl_type=str(dsl_type),
            attempts=attempt,
            usage=Usage(prompt_tokens, completion_tokens, total_tokens, cost_usd),
        )
    raise TranslationError(
        "Could not translate the request into a valid formula.",
        attempts=attempts,
        last_error=last_error,
    )


def _initial_message(prompt: str) -> str:
    return f"Translate this strategy description into one DSL formula:\n\n{prompt}"


def _repair_message(prompt: str, bad_formula: str, error: str) -> str:
    return (
        f"Translate this strategy description into one DSL formula:\n\n{prompt}\n\n"
        f"Your previous answer was:\n{bad_formula}\n\n"
        f"It failed validation with this error:\n{error}\n\n"
        "Return a corrected formula. Reply with ONLY the formula."
    )


def _extract_formula(text: str) -> str:
    """Удалить пробелы по краям и внешнее ограждение ``` , если модель его добавила."""
    stripped = text.strip()
    if stripped.startswith("```"):
        lines = stripped.splitlines()[1:]  # убрать открывающее ``` или ```lang
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        stripped = "\n".join(lines).strip()
    return stripped
