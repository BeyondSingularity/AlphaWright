"""Backtest: построение и исполнение портфеля по сигналу во времени с расчетом метрик."""

from __future__ import annotations

from backend.backtest.engine import BacktestConfig, BacktestResult, run_backtest
from backend.backtest.metrics import Metrics, compute_metrics

__all__ = [
    "BacktestConfig",
    "BacktestResult",
    "Metrics",
    "compute_metrics",
    "run_backtest",
]
