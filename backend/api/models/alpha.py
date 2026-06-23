"""Таблица ``alphas`` хранит формулы, сохранённые пользователями.

Alpha — это именованная DSL-формула с необязательным описанием. Перед сохранением
формула проходит разбор и проверку типов, поэтому в таблице не может оказаться
формула, которая не компилируется. Каждая запись принадлежит одному пользователю;
при удалении пользователя удаляются и все его формулы.

"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, DateTime, ForeignKey, String, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column

from backend.api.db import Base


class Alpha(Base):
    __tablename__ = "alphas"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    formula: Mapped[str] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text, default=None)
    ai_summary: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=dict, server_default=text("'{}'")
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
