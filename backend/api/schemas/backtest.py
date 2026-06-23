"""Схемы запросов и ответов для запуска и получения результатов бэктестов.

Один и тот же сохраненный бэктест может возвращаться в двух представлениях:

- :class:`BacktestSummary` — идентификатор, входные данные, параметры и сводные метрики.
  Используется при создании бэктеста и в списке результатов; содержит только основные данные.
- :class:`BacktestDetail` — сводная информация вместе с полной дневной историей
  :class:`BacktestHistory` (веса, сделки, стоимость портфеля, доходности и издержки;
  объем данных может составлять несколько МБ). Возвращается только детальным методом API
  и используется для визуализации истории состава портфеля.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from backend.data.tinvest._common import latest_complete_date


class BacktestParams(BaseModel):
    """Настройки одного бэктеста; значения по умолчанию соответствуют ``BacktestConfig``."""

    capital: float = Field(default=1_000_000.0, gt=0)
    aggressiveness: float = Field(default=1.0, ge=0, le=1)
    cap: float | None = Field(default=0.10, gt=0, le=1)
    adv_window: int = Field(default=20, ge=1)
    cost_model: Literal["proportional", "sqrt_impact"] = "proportional"
    tariff: Literal["investor", "trader", "premium"] = "investor"
    slippage_rate: float = Field(default=0.0, ge=0)
    impact_coef: float | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def _impact_coef_required_for_sqrt(self) -> BacktestParams:
        if self.cost_model == "sqrt_impact" and self.impact_coef is None:
            raise ValueError("impact_coef is required when cost_model is 'sqrt_impact'")
        return self


class BacktestRequest(BaseModel):
    """Схема запроса для запуска бэктеста. Нужно указать либо ``alpha_id``
    для сохраненной альфы, либо ``formula`` для разовой формулы."""

    alpha_id: int | None = None
    formula: str | None = None
    name: str | None = Field(default=None, max_length=200)
    universe: str | list[str]
    start: date
    end: date
    params: BacktestParams = Field(default_factory=BacktestParams)

    @model_validator(mode="after")
    def _exactly_one_source(self) -> BacktestRequest:
        if (self.alpha_id is None) == (self.formula is None):
            raise ValueError("provide exactly one of 'alpha_id' or 'formula'")
        if isinstance(self.universe, list) and not self.universe:
            raise ValueError("a custom universe must contain at least one ticker")
        if self.start > self.end:
            raise ValueError("start must not be after end")
        if self.end > latest_complete_date():
            raise ValueError("end must not be later than the last settled trading day (yesterday)")
        return self


class MetricsOut(BaseModel):
    """Итоговые метрики бэктеста; если значение не определено или равно NaN, возвращается None"""

    total_return: float | None
    ann_return: float | None
    ann_volatility: float | None
    sharpe: float | None
    max_drawdown: float | None
    avg_turnover: float | None
    total_cost: float | None


class BacktestHistory(BaseModel):
    """Полная история бэктеста по дням. Временные ряды имеют длину T; ``weights`` и ``trades``
    представлены матрицами ``T × N``, где строки соответствуют датам из ``timestamps``,
    а столбцы — тикерам из ``tickers``. Валовая и чистая дневная доходность выводятся
    из ``equity`` и ``costs``, поэтому не передаются отдельными полями."""

    timestamps: list[str]
    tickers: list[str]
    equity: list[float | None]
    costs: list[float | None]
    weights: list[list[float | None]]
    trades: list[list[float | None]]


class BacktestSummary(BaseModel):
    """Сводное представление бэктеста без объемной истории по дням."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    alpha_id: int | None
    name: str | None
    formula: str
    universe: str | list[str]
    period_start: date
    period_end: date
    params: BacktestParams
    metrics: MetricsOut
    ai_summary: dict[str, str]
    created_at: datetime


class BacktestDetail(BacktestSummary):
    """Детальное представление бэктеста с полной дневной историей."""

    history: BacktestHistory
