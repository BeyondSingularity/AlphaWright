"""Таблица ``replays`` хранит самодостаточные результаты replay-запусков.

Replay — это ограниченный по периоду и неизменяемый запуск, похожий на бэктест,
но использующий дискретное исполнение по лотам и денежным средствам по реальной
цене на 10:05. Как и бэктест, он сохраняет снимок ``formula``, зафиксированную
``universe``, период, параметры ``params``, итоговые метрики ``metrics`` и
подробную ежедневную историю ``history`` с лотами, сделками и стоимостью портфеля.

Поле ``history`` разделяется на уровне ответа API: при получении списка
возвращается только краткая сводка, а подробный endpoint дополнительно возвращает
полную историю. Поле ``alpha_id`` допускает NULL и при удалении исходной alpha
очищается через ``SET NULL``.

"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from sqlalchemy import JSON, Date, DateTime, ForeignKey, String, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column

from backend.api.db import Base


class Replay(Base):
    __tablename__ = "replays"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    alpha_id: Mapped[int | None] = mapped_column(
        ForeignKey("alphas.id", ondelete="SET NULL"), default=None
    )
    formula: Mapped[str] = mapped_column(Text)
    universe: Mapped[Any] = mapped_column(
        JSON
    )  # Название пресета или зафиксированный список тикеров.
    period_start: Mapped[date] = mapped_column(Date)
    period_end: Mapped[date] = mapped_column(Date)
    params: Mapped[dict[str, Any]] = mapped_column(JSON)
    metrics: Mapped[dict[str, Any]] = mapped_column(JSON)
    history: Mapped[dict[str, Any]] = mapped_column(JSON)
    name: Mapped[str | None] = mapped_column(String(200), default=None)
    ai_summary: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=dict, server_default=text("'{}'")
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
