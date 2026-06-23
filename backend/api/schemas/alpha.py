"""Схемы запросов и ответов для CRUD альф и проверки формул."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class AlphaCreate(BaseModel):
    """Создание сохранённой альфы. Формула проверяется перед сохранением."""

    name: str = Field(min_length=1, max_length=200)
    formula: str = Field(min_length=1)
    description: str | None = None


class AlphaUpdate(BaseModel):
    """Частичное обновление: пропущенные поля остаются без изменений."""

    name: str | None = Field(default=None, min_length=1, max_length=200)
    formula: str | None = Field(default=None, min_length=1)
    description: str | None = None


class AlphaOut(BaseModel):
    """Сохранённая альфа в формате ответа API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    formula: str
    description: str | None
    ai_summary: dict[str, str]
    created_at: datetime
    updated_at: datetime


class ValidateRequest(BaseModel):
    """Формула для разбора и проверки типов без запуска."""

    formula: str = Field(min_length=1)


class ValidateResult(BaseModel):
    """Результат успешной проверки: выведенный тип DSL."""

    formula: str
    type: str
