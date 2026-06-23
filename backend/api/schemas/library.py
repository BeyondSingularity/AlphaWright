"""Схемы запросов и ответов для библиотек плагинов.

Контракт API намеренно минимален: ``manifest`` передаётся как JSON-объект,
а его проверка выполняется слоем плагинов через ``Manifest.from_dict``.
Так схема манифеста остаётся единственным источником истины в ядре проекта
и не дублируется в схемах API.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

Visibility = Literal["private", "shared"]


class LibraryCreate(BaseModel):
    """Загрузка библиотеки: ``manifest``, ``payload`` и видимость.

    Для alias-библиотек ``payload`` не используется: их тела находятся в ``manifest``.
    Для operator/data-библиотек ``payload`` содержит исходный код на Python.
    """

    manifest: dict[str, Any]
    payload: str = ""
    visibility: Visibility = "private"


class VisibilityUpdate(BaseModel):
    """Изменение видимости библиотеки: ``private`` или ``shared``."""

    visibility: Visibility


class LibraryOut(BaseModel):
    """Краткое представление библиотеки без ``payload``."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    owner: str = Field(description="owner username — the first namespace segment")
    name: str
    kind: str
    visibility: Visibility
    version: str
    description: str
    members: list[str]
    created_at: datetime
    updated_at: datetime


class LibraryDetail(LibraryOut):
    """Детальное представление библиотеки с полным ``manifest`` и ``payload``."""

    manifest: dict[str, Any]
    payload: str
