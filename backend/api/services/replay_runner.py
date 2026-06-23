"""Запуск replay через стек дискретного исполнения и подготовка результата к сохранению.

Повторяет структуру :mod:`backend.api.services.backtest_runner`: compile → загрузка
данных для принятия решений → evaluate → построение матрицы цен исполнения на 10:05
из minute archive → запуск replay → JSON-совместимые ``metrics`` и ``history``.
Loader и archive передаются извне и создаются для каждого запроса, поэтому в тестах
их можно заменить синтетическими версиями без обращения к сети.

Если minute archive предварительно не заполнен для выбранных universe и периода,
матрица цен будет полностью состоять из NaN, а replay не откроет позиций и вернет
плоскую кривую. Это ожидаемое поведение: сначала нужно заполнить replay cache, а не
ошибка выполнения.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date
from typing import Any

import numpy as np

from backend.api.schemas.replay import ReplayParams
from backend.api.services.decision_data import evaluate_windowed
from backend.api.services.serialization import finite, imat, mat, vec
from backend.data.market_data import MarketDataLoader
from backend.data.minute_archive import MinuteArchive
from backend.dsl import compile_formula
from backend.forward.replay import ReplayConfig, run_replay
from backend.plugins import PluginRegistry


@dataclass(frozen=True)
class ReplayRunResult:
    """Метрики и история завершенного replay в сериализованном виде."""

    metrics: dict[str, float | None]
    history: dict[str, Any]


def run_user_replay(
    loader: MarketDataLoader,
    archive: MinuteArchive,
    formula: str,
    universe: str | list[str],
    start: date,
    end: date,
    params: ReplayParams,
    registry: PluginRegistry | None = None,
) -> ReplayRunResult:
    """Выполняет полный цикл replay: компиляцию, загрузку данных, исполнение и сериализацию."""
    ast = compile_formula(formula, registry) if registry else compile_formula(formula)
    md, signal = evaluate_windowed(loader, ast, universe, start, end, registry)
    exec_prices = (
        archive.read(list(md.tickers), start, end)
        .reindex(index=md.timestamps, columns=list(md.tickers))
        .to_numpy(dtype=np.float64)
    )
    config = ReplayConfig(
        capital=params.capital,
        aggressiveness=params.aggressiveness,
        cap=params.cap,
        tariff=params.tariff,
    )
    result = run_replay(signal, md, exec_prices, config)

    metrics = {k: finite(v) for k, v in asdict(result.metrics).items()}
    history = {
        "timestamps": result.timestamps.strftime("%Y-%m-%d").tolist(),
        "tickers": list(result.tickers),
        "equity": vec(result.equity),
        "values": mat(result.values),
        "cash": vec(result.cash),
        "costs": vec(result.costs),
        "lots": imat(result.lots),
    }
    return ReplayRunResult(metrics=metrics, history=history)
