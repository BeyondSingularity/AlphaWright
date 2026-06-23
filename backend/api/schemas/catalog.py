"""Модели ответов для каталога шаблонов, содержащего статические общедоступные справочные данные."""

from __future__ import annotations

from pydantic import BaseModel


class LocalizedText(BaseModel):
    """Краткий интерфейсный текст на русском и английском языках."""

    ru: str
    en: str


class TemplateOut(BaseModel):
    """Представление шаблона каталога"""

    slug: str
    category: str
    formula: str
    name: LocalizedText
    description: LocalizedText
