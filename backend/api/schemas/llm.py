"""Схемы запросов и ответов для вспомогательных API-методов LLM."""

from __future__ import annotations

from pydantic import BaseModel, Field


class TranslateRequest(BaseModel):
    """Описание стратегии на естественном языке для преобразования в DSL-формулу."""

    prompt: str = Field(min_length=1, max_length=2000)


class TranslateResult(BaseModel):
    """Проверенный результат преобразования: DSL-формула и определенный для нее тип.

    Описание действия формулы на естественном языке относится к отдельной
    функции AI-резюме для сохраненной альфы и не входит в результат преобразования.
    """

    dsl: str
    type: str


class SummaryResult(BaseModel):
    """Краткое описание, сгенерированное ИИ для одной локали: идея альфы или результат бэктеста."""

    lang: str
    summary: str
