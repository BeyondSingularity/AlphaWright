"""Таблица ``backtests`` хранит самодостаточные результаты запусков бэктеста.

Каждый бэктест содержит всё необходимое для повторного отображения и анализа:
снимок текста ``formula``, описание ``universe``, диапазон дат, параметры
``params``, итоговые метрики ``metrics`` и подробную ежедневную историю
``history`` с весами, сделками, доходностями, комиссиями и стоимостью портфеля.

Поле ``history`` является самым тяжёлым: оно может содержать одну или несколько
матриц размерности ``(T, N)`` и занимать несколько мегабайт JSON. Поэтому на
уровне API оно возвращается отдельно: список бэктестов содержит только сводную
информацию, а подробный endpoint дополнительно возвращает ``history``. Поле
``alpha_id`` допускает NULL и при удалении исходной alpha очищается через
``SET NULL``. Сам бэктест при этом сохраняется, потому что содержит собственный
снимок формулы.

"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from sqlalchemy import JSON, Date, DateTime, ForeignKey, String, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column

from backend.api.db import Base


class Backtest(Base):
    __tablename__ = "backtests"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    alpha_id: Mapped[int | None] = mapped_column(
        ForeignKey("alphas.id", ondelete="SET NULL"), default=None
    )
    formula: Mapped[str] = mapped_column(Text)
    universe: Mapped[Any] = mapped_column(JSON)  # название пресета (str) или список тикеров.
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
