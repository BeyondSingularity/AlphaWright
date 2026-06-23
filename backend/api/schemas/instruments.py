"""Схемы ответов для эндпоинта инструментов и наборов инструментов."""

from __future__ import annotations

from pydantic import BaseModel


class UniverseOut(BaseModel):
    """Пресет набора инструментов: имя и тикеры, которые задают ось N в расчётах."""

    name: str
    tickers: list[str]
