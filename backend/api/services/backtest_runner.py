"""Запуск backtest через весь вычислительный стек и подготовка результата к сохранению.

Это единственный сервис с основной бизнес-логикой: он выполняет цепочку
compile → load → evaluate → backtest, после чего преобразует объект
:class:`BacktestResult` из памяти в JSON-совместимые словари
(``metrics`` и полную ``history``) для записи в таблицу ``backtests``.

:class:`MarketDataLoader` передается извне: он создается для каждого запроса
на основе токена пользователя через зависимость ``get_market_data_loader``.
Здесь loader не создается, поэтому слой данных легко заменить на синтетический
в тестах без обращения к сети.

Ошибки DSL здесь не перехватываются: ``compile_formula`` пробрасывает ``DslError``
до обработчика уровня приложения, который формирует 4xx-ответ с указанием позиции
ошибки (см. main.py).

В JSON нет NaN/Inf, а наши матрицы могут содержать много NaN: начальные строки
для прогрева оконных вычислений и пропуски в данных. Поэтому каждое число проходит
через :func:`finite`, которая заменяет неконечные значения на ``None``. Так
сохраненный JSON остается корректным, а ответ API честно отражает отсутствующие
ячейки данных.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date
from typing import Any

from backend.api.schemas.backtest import BacktestParams
from backend.api.services.decision_data import evaluate_windowed
from backend.api.services.serialization import finite, mat, vec
from backend.backtest import BacktestConfig, run_backtest
from backend.data.market_data import MarketDataLoader
from backend.dsl import compile_formula
from backend.execution import ProportionalCost, SqrtImpactCost
from backend.execution.costs import CostModel
from backend.plugins import PluginRegistry


@dataclass(frozen=True)
class RunResult:
    """Метрики и история завершенного backtest в сериализованном виде."""

    metrics: dict[str, float | None]
    history: dict[str, Any]


def _cost_model(params: BacktestParams) -> CostModel:
    if params.cost_model == "sqrt_impact":
        assert params.impact_coef is not None  # Гарантируется валидацией BacktestParams
        return SqrtImpactCost.from_tariff(params.tariff, impact_coef=params.impact_coef)
    return ProportionalCost.from_tariff(params.tariff, slippage_rate=params.slippage_rate)


def run_user_backtest(
    loader: MarketDataLoader,
    formula: str,
    universe: str | list[str],
    start: date,
    end: date,
    params: BacktestParams,
    registry: PluginRegistry | None = None,
) -> RunResult:
    """Выполняет полный цикл backtest: компиляцию, загрузку данных, вычисление и сериализацию.

    ``registry`` задает доступные плагины и используется для проверки типов формулы,
    а также для вычисления плагинных операторов и источников данных.
    """
    ast = compile_formula(formula, registry) if registry else compile_formula(formula)
    md, signal = evaluate_windowed(loader, ast, universe, start, end, registry)
    config = BacktestConfig(
        capital=params.capital,
        aggressiveness=params.aggressiveness,
        cap=params.cap,
        cost_model=_cost_model(params),
        adv_window=params.adv_window,
    )
    result = run_backtest(signal, md, config)

    metrics = {k: finite(v) for k, v in asdict(result.metrics).items()}
    history = {
        "timestamps": result.timestamps.strftime("%Y-%m-%d").tolist(),
        "tickers": list(result.tickers),
        "equity": vec(result.equity),
        "costs": vec(result.costs),
        "weights": mat(result.weights),
        "trades": mat(result.trades),
    }
    return RunResult(metrics=metrics, history=history)
