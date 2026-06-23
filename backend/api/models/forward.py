"""Таблицы форвардного тестирования: активная симуляция торговли и история исполнений.

``forward_tests`` содержит сохраняемое состояние, с которым работает cron-процесс:
признак активности ``is_running``, зафиксированные ``universe`` и ``params``,
идентификатор песочного счёта ``sandbox_account_id`` и дату последнего исполнения
``last_execution_date``. Дата последнего исполнения используется для идемпотентности:
при перезапуске, пропущенном запуске cron или повторном запуске за ту же дату
операции не выполняются повторно. Формула ``formula`` сохраняется как отдельный
снимок, поэтому изменение исходной alpha не нарушает работу уже запущенного теста.

``forward_test_history`` хранит снимки отдельных исполнений: стоимость портфеля
и удерживаемые позиции. По этим данным фронтенд строит временной ряд.

"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from sqlalchemy import JSON, Boolean, Date, DateTime, Float, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from backend.api.db import Base


class ForwardTest(Base):
    __tablename__ = "forward_tests"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    alpha_id: Mapped[int | None] = mapped_column(
        ForeignKey("alphas.id", ondelete="SET NULL"), default=None
    )
    formula: Mapped[str] = mapped_column(Text)
    universe: Mapped[Any] = mapped_column(
        JSON
    )  # Состав инструментов, зафиксированный при запуске теста.
    params: Mapped[dict[str, Any]] = mapped_column(
        JSON
    )  # агрессивность, капитал, лимит позиции и тариф.
    sandbox_account_id: Mapped[str] = mapped_column(String)
    is_running: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default="true", index=True
    )
    last_execution_date: Mapped[date | None] = mapped_column(Date, default=None)
    name: Mapped[str | None] = mapped_column(String(200), default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ForwardTestHistory(Base):
    __tablename__ = "forward_test_history"

    id: Mapped[int] = mapped_column(primary_key=True)
    test_id: Mapped[int] = mapped_column(
        ForeignKey("forward_tests.id", ondelete="CASCADE"), index=True
    )
    executed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    portfolio_value: Mapped[float] = mapped_column(Float)
    positions: Mapped[dict[str, Any]] = mapped_column(JSON)
