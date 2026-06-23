"""Предпросмотр формулы на фиксированной синтетической выборке без токена.

В отличие от backtest, replay и forward-test, которым нужны брокерский токен
и реальные данные, preview выполняет формулу через тот же путь compile + evaluate,
но на небольшой фиксированной синтетической выборке :class:`MarketData`, заданной
в этом модуле. В ответ возвращаются входные данные, на которые ссылается формула,
и итоговый сигнал. Это вспомогательный инструмент для редактора: пользователь
вводит формулу и видит соответствующие матрицы T×N. Результат детерминированный:
используется подготовленный генератор с фиксированным seed, без сети и без токена.

Выборка подготовлена вручную, а не является случайным блужданием. У каждого
инструмента есть различимая траектория: плавный тренд, медленная волна и небольшой
шум. Два инструмента из сектора ``financial`` движутся близко друг к другу, поэтому
``indneutralize`` и ``correlation`` дают осмысленный результат. Значения O/H/L имеют
небольшие независимые внутридневные спреды, поэтому формулы диапазона, например
``(close-open)/(high-low)``, не становятся постоянными. 30 торговых дней × 5
инструментов достаточно для распространенных окон до 20 дней включительно; для
глубоко вложенных или очень длинных окон будут видны прогревочные NaN, что корректно
отражает нехватку истории.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from backend.api.services.serialization import mat
from backend.data.market_data import MarketData
from backend.dsl import compile_formula
from backend.dsl.ast_nodes import (
    AdvInput,
    BinaryOp,
    Call,
    Comparison,
    Expr,
    IndClassRef,
    Input,
    Logical,
    Number,
    Ternary,
    UnaryOp,
)
from backend.evaluator import EvalContext, evaluate
from backend.plugins import PluginRegistry

_TICKERS = ("AAA", "BBB", "CCC", "DDD", "EEE")
_SECTORS = ("energy", "energy", "energy", "financial", "financial")
_ISSUE_SIZES = (1_000_000, 2_000_000, 1_500_000, 800_000, 1_200_000)
_N_DAYS = 30

# Форма кривой для каждого инструмента:
# базовая цена, дневной тренд, амплитуда волны, период волны, фаза.
# AAA растет, BBB снижается, CCC колеблется около одного уровня,
# DDD и EEE из сектора financial движутся почти параллельно и поэтому коррелируют.
_CURVES = (
    (100.0, 0.60, 2.0, 15.0, 0.00),
    (120.0, -0.50, 2.0, 12.0, 0.30),
    (90.0, 0.05, 5.0, 8.0, 0.60),
    (50.0, 0.30, 1.5, 20.0, 0.10),
    (55.0, 0.35, 1.5, 20.0, 0.15),
)


def _build_sample() -> MarketData:
    """Фиксированная синтетическая выборка, один раз созданная по детерминированному сценарию."""
    rng = np.random.default_rng(20240102)
    days = np.arange(_N_DAYS, dtype=np.float64)[:, np.newaxis]
    base, trend, amp, period, phase = (np.array(col) for col in zip(*_CURVES, strict=True))
    wave = amp * np.sin(2 * np.pi * (days / period + phase))
    close = base + trend * days + wave + rng.normal(0.0, 0.4, (_N_DAYS, len(_TICKERS)))

    open_ = close * (
        1.0 + rng.normal(0.0, 0.006, close.shape)
    )  # Моделируем отличие цены открытия от закрытия.
    half_range = rng.uniform(
        0.004, 0.012, close.shape
    )  # Моделируем ширину внутридневного диапазона.
    high = np.maximum(open_, close) * (1.0 + half_range)
    low = np.minimum(open_, close) * (1.0 - half_range)
    base_vol = np.array([1.2e6, 9.0e5, 1.5e6, 6.0e5, 8.0e5])
    volume = base_vol * (
        1.0 + 0.2 * np.sin(2 * np.pi * days / 10.0) + rng.uniform(0.0, 0.1, close.shape)
    )

    return MarketData(
        timestamps=pd.bdate_range("2024-01-02", periods=_N_DAYS),
        tickers=_TICKERS,
        figis=tuple(f"FIGI_{t}" for t in _TICKERS),
        sectors=_SECTORS,
        issue_sizes=_ISSUE_SIZES,
        lot_sizes=tuple(1 for _ in _TICKERS),
        open=open_,
        high=high,
        low=low,
        close=close,
        volume=volume,
    )


#: Создается один раз при импорте. Выборка не меняется, поэтому все preview используют ее совместно.
_SAMPLE = _build_sample()


@dataclass(frozen=True)
class PreviewResult:
    """Результат preview: оси выборки, использованные входные данные и итоговый сигнал."""

    timestamps: list[str]
    tickers: list[str]
    inputs: dict[str, list[list[float | None]]]
    signal: list[list[float | None]]
    sectors: list[str] | None = None


def _referenced_inputs(node: Expr, found: dict[str, None]) -> None:
    """Собирает встроенные входные поля, на которые ссылается ``node``, в порядке первого появления.

    Обычный ``Input`` добавляет свое имя, а ``AdvInput`` добавляет ``advN``.
    Плагинные листья с namespace и селектор группировки ``IndClass`` пропускаются:
    они не являются обычными входными таблицами T×N.
    """
    match node:
        case Input(name=name, namespace=None):
            found[name] = None
        case AdvInput(window=window):
            found[f"adv{window}"] = None
        case Input() | IndClassRef() | Number():
            pass
        case UnaryOp(operand=operand):
            _referenced_inputs(operand, found)
        case (
            BinaryOp(left=left, right=right)
            | Comparison(left=left, right=right)
            | Logical(left=left, right=right)
        ):
            _referenced_inputs(left, found)
            _referenced_inputs(right, found)
        case Ternary(cond=cond, if_true=if_true, if_false=if_false):
            _referenced_inputs(cond, found)
            _referenced_inputs(if_true, found)
            _referenced_inputs(if_false, found)
        case Call(args=args):
            for arg in args:
                _referenced_inputs(arg, found)


def _uses_indclass(node: Expr) -> bool:
    """Возвращает True, если формула использует группировку по сектору.

    Такая группировка задается селектором ``IndClass``: вторым аргументом
    ``indneutralize``. Результат определяет, нужно ли возвращать секторы выборки
    в preview, чтобы легенда в редакторе появлялась только когда она действительно нужна.
    """
    match node:
        case IndClassRef():
            return True
        case UnaryOp(operand=operand):
            return _uses_indclass(operand)
        case (
            BinaryOp(left=left, right=right)
            | Comparison(left=left, right=right)
            | Logical(left=left, right=right)
        ):
            return _uses_indclass(left) or _uses_indclass(right)
        case Ternary(cond=cond, if_true=if_true, if_false=if_false):
            return _uses_indclass(cond) or _uses_indclass(if_true) or _uses_indclass(if_false)
        case Call(args=args):
            return any(_uses_indclass(arg) for arg in args)
        case _:
            return False


def run_preview(formula: str, registry: PluginRegistry | None = None) -> PreviewResult:
    """Компилирует и вычисляет ``formula`` на фиксированной выборке, возвращая входы и сигнал.

    ``registry`` задает область плагинов вызывающей стороны: через нее выполняется
    проверка типов формулы и вычисление плагинных элементов. ``DslError`` пробрасывается
    до обработчика уровня приложения, который возвращает 422, как и в остальных местах,
    где компилируется формула. Если формула возвращает скаляр, сигнал расширяется
    до формы выборки согласно общему контракту evaluator.
    """
    ast = compile_formula(formula, registry) if registry is not None else compile_formula(formula)
    signal = evaluate(ast, _SAMPLE, registry)

    ctx = EvalContext(_SAMPLE, registry)
    names: dict[str, None] = {}
    _referenced_inputs(ast, names)
    inputs: dict[str, list[list[float | None]]] = {}
    for name in names:
        matrix = ctx.adv(int(name[3:])) if name.startswith("adv") else ctx.input(name)
        inputs[name] = mat(matrix)

    timestamps: list[str] = _SAMPLE.timestamps.strftime("%Y-%m-%d").tolist()
    return PreviewResult(
        timestamps=timestamps,
        tickers=list(_SAMPLE.tickers),
        inputs=inputs,
        signal=mat(signal),
        sectors=list(_SAMPLE.sectors) if _uses_indclass(ast) else None,
    )


__all__: list[str] = ["PreviewResult", "run_preview"]
