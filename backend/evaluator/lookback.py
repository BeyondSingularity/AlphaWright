"""Сколько истории нужно формуле до первого корректного значения.

Оператор со скользящим окном не может выдать значение, пока не накопит полное
окно предыдущих данных: delay(close, 5) даёт NaN в первых 5 строках,
stddev(close, 20) — в первых 19, а периоды прогрева *складываются* при
вложенности операторов: delta(delay(close, 5), 5) требует 10 строк.
Если backtest загружает рыночные данные ровно с запрошенной даты start,
эти строки прогрева попадают *внутрь* измеряемого периода, и сигнал там остаётся
NaN.

:func:`max_lookback` точно вычисляет этот прогрев — в **торговых днях** — обходя
типизированное AST и повторяя правила окон из :mod:`backend.evaluator.operators`.
Вызывающий код, например runner для backtest/replay или шаг live-режима,
добавляет столько истории перед началом периода, чтобы сигнал был корректным уже
с первого отчётного дня. Возможность вычислить это *статически* — прямое
преимущество формализованного DSL: формула является настоящим деревом, которое
можно анализировать, а не непрозрачным выражением Python.

**Связь с evaluator:** правила по операторам ниже должны оставаться согласованными
с operators.py. Это проверяет tests/evaluator/test_lookback.py: тесты
вычисляют показательные формулы и проверяют, что сигнал становится конечным
ровно на строке max_lookback.

**Plugins** обрабатываются оптимистично: вызов plugin-оператора или псевдонима,
то есть вызов с namespace, считается не имеющим собственного окна и добавляет
только максимальный lookback своих аргументов. Мы не можем заглянуть внутрь
оператора, выполняемого в sandbox, и ошибка в эту сторону редко критична:
plugin-формула может сохранить несколько начальных NaN. Для встроенных операторов
расчёт точный.
"""

from __future__ import annotations

import math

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

#: Операторы со скользящим окном: значение в строке t использует строки
#: t-d+1 .. t и добавляет d - 1 строк прогрева.
_TRAILING = frozenset(
    {
        "sum",
        "product",
        "stddev",
        "ts_rank",
        "ts_min",
        "ts_max",
        "ts_argmax",
        "ts_argmin",
        "decay_linear",
    }
)
#: Операторы сдвига (delay/delta): значение в строке t читает строку
#: t-d и добавляет d строк прогрева.
_SHIFT = frozenset({"delay", "delta"})

#: Скользящие операторы по двум полям: добавляют d - 1 к максимальному
#: lookback двух полей-аргументов.
_PAIR_WINDOW = frozenset({"correlation", "covariance"})

#: Запас в календарных днях при переводе lookback в торговых днях в диапазон
#: загрузки: его хватает, чтобы покрыть самую длинную паузу MOEX, примерно
#: 8-дневные январские каникулы, вместе с прилегающими выходными. Поэтому
#: загруженный интервал содержит нужные lookback торговых дней.
_HOLIDAY_BUFFER_DAYS = 14


def max_lookback(node: Expr) -> int:
    """История в торговых днях, нужная формуле до первой строки без NaN: не меньше 0.

    Встроенные операторы рассчитываются точно по их оконным аргументам; plugin-вызовы
    с установленным node.namespace считаются не имеющими собственного окна.
    """
    match node:
        case Number() | IndClassRef():
            return 0
        case Input(name=name, namespace=ns):
            # returns = close/delay(close, 1)-1, поэтому требует 1 строку прогрева;
            # остальные сырые/производные входы и plugin-источники данных прогрева не требуют.
            return 1 if (ns is None and name == "returns") else 0
        case AdvInput(window=window):
            return max(0, window - 1)  # среднее оборота за последние N дней
        case UnaryOp(operand=operand):
            return max_lookback(operand)
        case (
            BinaryOp(left=left, right=right)
            | Comparison(left=left, right=right)
            | Logical(left=left, right=right)
        ):
            return max(max_lookback(left), max_lookback(right))
        case Ternary(cond=cond, if_true=if_true, if_false=if_false):
            return max(max_lookback(cond), max_lookback(if_true), max_lookback(if_false))
        case Call(name=name, args=args, namespace=ns):
            return _call_lookback(name, args, ns is not None)
    raise AssertionError(f"unhandled AST node {type(node).__name__}")  # pragma: no cover


def warmup_calendar_days(lookback: int) -> int:
    """Сколько календарных дней нужно отступить назад, чтобы получить lookback торговых дней.

    Торговые дни составляют примерно 5/7 календарных дней. Мы берём запас:
    умножаем на 1.5 и добавляем буфер на праздники, потому что загрузка кэшируется
    и стоит дёшево, а слишком короткий прогрев лишь оставит несколько начальных NaN,
    но не приведёт к ошибке. Возвращает 0, если прогрев не нужен.
    """
    if lookback <= 0:
        return 0
    return math.ceil(lookback * 1.5) + _HOLIDAY_BUFFER_DAYS


def _call_lookback(name: str, args: tuple[Expr, ...], is_plugin: bool) -> int:
    if is_plugin:  # непрозрачный sandbox-оператор или псевдоним: считаем его безоконным
        return _max_arg(args)
    if name in _SHIFT:  # delay(x, d) / delta(x, d) читают строку t-d
        return max_lookback(args[0]) + _window(args[1])
    if name in _TRAILING:  # скользящее окно из d строк
        return max_lookback(args[0]) + max(0, _window(args[1]) - 1)
    if name in _PAIR_WINDOW:  # correlation/covariance по двум полям
        return max(max_lookback(args[0]), max_lookback(args[1])) + max(0, _window(args[2]) - 1)
    if name in ("min", "max"):
        # Перегрузка: константный второй аргумент означает форму временного ряда
        # с окном d; второй аргумент Field означает поэлементную операцию.
        # Это повторяет выбор реализации в evaluator через `_is_field`.
        constant = _const(args[1])
        if constant is not None:
            return max_lookback(args[0]) + max(0, math.floor(constant) - 1)
        return _max_arg(args)
    # Межинструментальные / поэлементные / сохраняющие форму операции:
    # rank, scale, abs, log, sign, indneutralize, signedpower. Они не сдвигают
    # время, поэтому берём только максимум по аргументам-значениям.
    return _max_arg(args)


def _max_arg(args: tuple[Expr, ...]) -> int:
    return max((max_lookback(a) for a in args), default=0)


def _window(node: Expr) -> int:
    """Целочисленное окно константного скалярного аргумента: округляется вниз, минимум 0.

    Соответствует operators._window: проверка типов гарантирует, что аргумент —
    константный Scalar<Number>, поэтому он всегда сворачивается в число.
    """
    value = _const(node)
    return 0 if value is None else max(0, math.floor(value))


def _const(node: Expr) -> float | None:
    """Сворачивает константное числовое скалярное выражение в float или None.

    Оконные аргументы являются константными скалярами: литералами или арифметикой
    над ними. Они не зависят от рыночных данных, поэтому здесь не нужно обращаться
    к данным.
    """
    match node:
        case Number(value=value):
            return value
        case UnaryOp(op=op, operand=operand):
            inner = _const(operand)
            return None if inner is None else (inner if op == "+" else -inner)
        case BinaryOp(op=op, left=left, right=right):
            a, b = _const(left), _const(right)
            if a is None or b is None:
                return None
            try:
                match op:
                    case "+":
                        return a + b
                    case "-":
                        return a - b
                    case "*":
                        return a * b
                    case "/":
                        return a / b
                    case "^":
                        power = a**b  # отрицательное основание и дробная степень дают complex
                        return float(power) if isinstance(power, (int, float)) else None
            except (ZeroDivisionError, ValueError, OverflowError):
                return None
            return None  # pragma: no cover - парсер создаёт только перечисленные выше операторы
        case _:
            return None
