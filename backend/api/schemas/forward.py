"""Схемы запросов и ответов для live forward-теста.

Forward-test — долговременная проверка стратегии, которая продолжается во времени,
в отличие от ограниченных по периоду backtest и replay. Поэтому для него используются
две формы данных: статус ``ForwardSummary`` с признаком выполнения и датой последнего
запуска, а также отдельная серия ``ForwardHistoryPoint`` для истории стоимости
портфеля и позиций.

Параметра ``tariff`` здесь нет: комиссия в live-режиме определяется тем, что
фактически списывает sandbox.
"""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ForwardParams(BaseModel):
    """Параметры одного forward-теста; capital задаёт сумму пополнения sandbox-счёта при запуске"""

    capital: float = Field(default=1_000_000.0, gt=0)
    aggressiveness: float = Field(default=1.0, ge=0, le=1)
    cap: float | None = Field(default=0.10, gt=0, le=1)


class ForwardStartRequest(BaseModel):
    """Запуск forward-теста. Нужно передать ровно один источник: alpha_id или разовую formula"""

    alpha_id: int | None = None
    formula: str | None = None
    name: str | None = Field(default=None, max_length=200)
    universe: str | list[str]
    params: ForwardParams = Field(default_factory=ForwardParams)

    @model_validator(mode="after")
    def _exactly_one_source(self) -> ForwardStartRequest:
        if (self.alpha_id is None) == (self.formula is None):
            raise ValueError("provide exactly one of 'alpha_id' or 'formula'")
        if isinstance(self.universe, list) and not self.universe:
            raise ValueError("a custom universe must contain at least one ticker")
        return self


class ForwardSummary(BaseModel):
    """Строка статуса forward-теста; зафиксированный universe хранится как список тикеров."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    alpha_id: int | None
    name: str | None
    formula: str
    universe: list[str]
    params: ForwardParams
    is_running: bool
    last_execution_date: date | None
    created_at: datetime


class ForwardPosition(BaseModel):
    """Одна удерживаемая позиция в снимке портфеля.

    ``lots`` — целое число лотов, ``value`` — рыночная стоимость позиции в рублях
    с учётом знака: короткие позиции имеют отрицательное значение. Отношение
    ``value / portfolio_value`` даёт долю позиции в портфеле и используется для
    проверки ограничения ``cap``.
    """

    lots: int
    value: float


class ForwardHistoryPoint(BaseModel):
    """Один снимок выполнения: стоимость портфеля и удерживаемые позиции.

    Позиции представлены как отображение ``ticker`` → ``lots`` и ``value``.
    """

    model_config = ConfigDict(from_attributes=True)

    executed_at: datetime
    portfolio_value: float
    positions: dict[str, ForwardPosition]
