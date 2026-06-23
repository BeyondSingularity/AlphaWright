"""Таблица ``libraries`` хранит пользовательские библиотеки расширений.

Каждая запись описывает одну библиотеку: набор алиасов, Python-операторов или
источников данных на Python. ``manifest`` в формате JSON задаёт элементы библиотеки
и их сигнатуры, а ``payload`` хранит код: DSL-текст для алиасов либо Python-код
для операторов и источников данных.

Перед сохранением библиотека валидируется: разбирается ``manifest``, проверяются
типы в телах алиасов и статически проверяется наличие точек входа для Python-кода.
Поэтому в таблице не может оказаться библиотека, которую невозможно загрузить.

``visibility`` управляет доступом к уже созданной библиотеке: ``private`` оставляет
доступ только владельцу, а ``shared`` позволяет любому аккаунту на этом экземпляре
использовать ссылки вида ``owner::lib::member``. Правила создания библиотек
разных типов задаются отдельно уровнем поддержки плагинов в развёртывании:
алиасы может создавать любой пользователь, а операторы и источники данных —
только в закрытом режиме с поддержкой пользовательского кода.

"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, DateTime, ForeignKey, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from backend.api.db import Base


class Library(Base):
    __tablename__ = "libraries"
    __table_args__ = (UniqueConstraint("owner_user_id", "name", name="uq_library_owner_name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    owner_user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(64))
    kind: Mapped[str] = mapped_column(String(16))
    visibility: Mapped[str] = mapped_column(String(16), default="private")
    version: Mapped[str] = mapped_column(String(32), default="0.1.0")
    description: Mapped[str] = mapped_column(Text, default="")
    manifest: Mapped[dict[str, Any]] = mapped_column(JSON)
    payload: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
