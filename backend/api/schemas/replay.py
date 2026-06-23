"""Схемы запросов и ответов для запуска и просмотра replay.

Replay повторяет двухуровневое хранение backtest: краткая сводка при выводе списка
и создании, полная история при просмотре деталей. При этом история replay является
дискретной: используются целочисленные ``lots`` и ``trades``, а не веса, а также
ряды стоимости портфеля и затрат. Метрики имеют тот же формат, что и в backtest
(:class:`~backend.api.schemas.backtest.MetricsOut`), и используются здесь повторно.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from backend.api.schemas.backtest import MetricsOut
from backend.data.tinvest._common import latest_complete_date


class ReplayParams(BaseModel):
    """Настройки одного replay; значения по умолчанию соответствуют ReplayConfig"""

    capital: float = Field(default=1_000_000.0, gt=0)
    aggressiveness: float = Field(default=1.0, ge=0, le=1)
    cap: float | None = Field(default=0.10, gt=0, le=1)
    tariff: Literal["investor", "trader", "premium"] = "investor"


class ReplayRequest(BaseModel):
    """Запрос на запуск replay. Необходимо указать ровно один источник: alpha_id или formula"""

    alpha_id: int | None = None
    formula: str | None = None
    name: str | None = Field(default=None, max_length=200)
    universe: str | list[str]
    start: date
    end: date
    params: ReplayParams = Field(default_factory=ReplayParams)

    @model_validator(mode="after")
    def _exactly_one_source(self) -> ReplayRequest:
        if (self.alpha_id is None) == (self.formula is None):
            raise ValueError("provide exactly one of 'alpha_id' or 'formula'")
        if isinstance(self.universe, list) and not self.universe:
            raise ValueError("a custom universe must contain at least one ticker")
        if self.start > self.end:
            raise ValueError("start must not be after end")
        if self.end > latest_complete_date():
            raise ValueError("end must not be later than the last settled trading day (yesterday)")
        return self


class ReplayHistory(BaseModel):
    """Полная дневная история replay: строки соответствуют дням из timestamps, столбцы — tickers

    ``values`` содержит подписанную матрицу ``T × N`` рыночной стоимости каждой позиции
    в рублях: короткие позиции имеют отрицательное значение. ``cash`` содержит дневной
    остаток денежных средств; вместе они сходятся к ``equity`` по формуле
    ``equity = cash + Σ values``. ``lots`` содержит целочисленную матрицу позиций
    ``T × N``. Дневные доходности по отношению ``equity`` и заявки в лотах по разности
    ``lots`` можно вывести из этих данных, поэтому отдельно они не хранятся.
    """

    timestamps: list[str]
    tickers: list[str]
    equity: list[float | None]
    values: list[list[float | None]]
    cash: list[float | None]
    costs: list[float | None]
    lots: list[list[int]]


class ReplaySummary(BaseModel):
    """Краткое представление replay без полной дневной истории."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    alpha_id: int | None
    name: str | None
    formula: str
    universe: str | list[str]
    period_start: date
    period_end: date
    params: ReplayParams
    metrics: MetricsOut
    ai_summary: dict[str, str]
    created_at: datetime


class ReplayDetail(ReplaySummary):
    """Replay с полной дневной историей."""

    history: ReplayHistory
