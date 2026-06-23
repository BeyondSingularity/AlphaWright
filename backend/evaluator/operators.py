"""Семантика операторов: поведение, которое в фазе 2 было описано только сигнатурами.

Все функции здесь — чистые операции NumPy над матрицей T×N: строки соответствуют
времени, столбцы — инструментам. Значение — это либо скаляр float, либо
Field, то есть двумерный массив (T, N). Операторы временных рядов работают
вдоль столбца (ось 0), а межинструментальные операторы (rank, scale,
indneutralize) — вдоль строки (ось 1). Именно здесь исправляется ограничение
предыдущей версии с обработкой инструментов по отдельности: доступна вся матрица,
поэтому ранжирование по строке корректно по построению.

- **NaN не поглощается неявно.** Межинструментальные операции ранжируют или
  обрабатывают только непустые значения строки и оставляют ячейки с NaN без
  изменений. Скользящее окно временного ряда, содержащее NaN, также даёт NaN:
  требуется полностью заполненное окно. То же относится к первым d - 1
  строкам прогрева. Сравнения распространяют NaN дальше — NaN на входе даёт NaN
  на выходе, а не неявный 0.
- **Окна округляются вниз** до int: у Kakushadze нецелое d превращается
  в floor(d). Показатели степени и целевые значения scale не округляются,
  это обычные вещественные числа.
- rank и ts_rank возвращают процентильные ранги с усреднением совпадений,
  в диапазоне (0, 1].
- signedpower(x, a) = sign(x)·|x|^a; это степень с сохранением знака, а не
  избыточная формула x^a из приложения.
- min и max перегружены по второму аргументу: если это Field, операция
  поэлементная; если скаляр — это минимум или максимум по временному окну.

NaN и inf, возникающие при делении, логарифме неположительных значений и
корреляции с нулевой дисперсией, ожидаемы и соответствуют выбранной семантике.
Поэтому арифметика выполняется внутри np.errstate(...), чтобы не засорять
вывод предупреждениями.
"""

from __future__ import annotations

import warnings
from collections.abc import Callable
from typing import cast

import numpy as np
from numpy.typing import NDArray

from backend.types import Field

#: Результат вычисления любого узла AST: скаляр или Field.
Value = float | Field


def _is_field(v: Value) -> bool:
    return isinstance(v, np.ndarray)


def _scalarize(result: NDArray[np.float64], *operands: Value) -> Value:
    """Сохраняет различие между скаляром и Field: возвращает Field, если хотя бы один был Field."""
    if any(_is_field(v) for v in operands):
        return result
    return float(result)


def _nan_mask(*vals: Value) -> NDArray[np.bool_]:
    """Поэлементная проверка: есть ли NaN хотя бы в одном операнде"""
    mask: NDArray[np.bool_] | bool = False
    for v in vals:
        mask = mask | np.isnan(v)
    return np.asarray(mask)


def _window(d: float) -> int:
    """Округляет число дней, возможно нецелое, вниз до целой длины окна."""
    return int(np.floor(float(d)))


def _windows(x: Field, d: int) -> NDArray[np.float64]:
    """Скользящие окна длины d вдоль времени: форма (T-d+1, N, d).

    Последняя ось идёт от старого к новому, поэтому [..., -1] — текущий день.
    """
    return np.lib.stride_tricks.sliding_window_view(x, d, axis=0)


def _trailing(x: Field, d: int, reduce: Callable[[NDArray[np.float64]], Field]) -> Field:
    """Применяет reduce к каждому скользящему окну длины d и заполняет прогрев NaN.

    reduce преобразует стек окон (M, N, d) в (M, N). Строки до появления
    полного окна остаются NaN. Если окно невозможно построить — d больше длины
    истории или неположительно, — результат полностью состоит из NaN.
    """
    out = np.full_like(x, np.nan)
    if d <= 0 or d > x.shape[0]:
        return out
    out[d - 1 :] = reduce(_windows(x, d))
    return out


def absolute(x: Value) -> Value:
    return _scalarize(np.abs(x), x)


def log(x: Value) -> Value:
    with np.errstate(divide="ignore", invalid="ignore"):
        return _scalarize(np.log(x), x)


def sign(x: Value) -> Value:
    return _scalarize(np.sign(x), x)


def signedpower(x: Value, a: Value) -> Value:
    """sign(x)·|x|^a — степень с сохранением знака; a может быть Field или скаляром."""
    with np.errstate(divide="ignore", invalid="ignore"):
        return _scalarize(np.sign(x) * np.abs(x) ** a, x, a)


def unary(op: str, a: Value) -> Value:
    return a if op == "+" else -a


def binary(op: str, a: Value, b: Value) -> Value:
    """+ - * / ^; ^ — обычная степень, для степени с сохранением знака есть signedpower."""
    with np.errstate(divide="ignore", invalid="ignore"):
        match op:
            case "+":
                r = np.add(a, b)
            case "-":
                r = np.subtract(a, b)
            case "*":
                r = np.multiply(a, b)
            case "/":
                r = np.divide(a, b)
            case "^":
                r = np.power(a, b)
            case _:  # pragma: no cover
                raise ValueError(f"unknown binary operator {op!r}")
    return _scalarize(np.asarray(r), a, b)


def compare(op: str, a: Value, b: Value) -> Value:
    """< > <= >= == != → 0/1; NaN на входе даёт NaN на выходе, а не неявный 0."""
    with np.errstate(invalid="ignore"):
        match op:
            case "<":
                r = np.less(a, b)
            case ">":
                r = np.greater(a, b)
            case "<=":
                r = np.less_equal(a, b)
            case ">=":
                r = np.greater_equal(a, b)
            case "==":
                r = np.equal(a, b)
            case "!=":
                r = np.not_equal(a, b)
            case _:  # pragma: no cover
                raise ValueError(f"unknown comparison operator {op!r}")
    out = np.where(_nan_mask(a, b), np.nan, np.asarray(r, dtype=np.float64))
    return _scalarize(out, a, b)


def logical(op: str, a: Value, b: Value) -> Value:
    """|| && для операндов 0/1; NaN распространяется дальше."""
    left = np.asarray(a) != 0
    right = np.asarray(b) != 0
    r = (left & right) if op == "&&" else (left | right)
    out = np.where(_nan_mask(a, b), np.nan, r.astype(np.float64))
    return _scalarize(out, a, b)


def ternary(cond: Value, a: Value, b: Value) -> Value:
    """cond ? a : b: условие NaN даёт NaN, а не неявный выбор ветви."""
    chosen = np.where(np.asarray(cond) != 0, a, b)
    out = np.where(_nan_mask(cond), np.nan, chosen.astype(np.float64))
    return _scalarize(out, cond, a, b)


def _avg_rank(a: NDArray[np.float64]) -> NDArray[np.float64]:
    """Ранги одномерного массива с усреднением совпадений, от 1 до n"""
    sorter = np.argsort(a, kind="stable")
    inv = np.empty(sorter.size, dtype=np.intp)
    inv[sorter] = np.arange(sorter.size)
    a_sorted = a[sorter]
    obs = np.r_[True, a_sorted[1:] != a_sorted[:-1]]
    dense = np.cumsum(obs)[inv]
    counts = np.r_[np.flatnonzero(obs), a.size]
    return cast(NDArray[np.float64], 0.5 * (counts[dense] + counts[dense - 1] + 1))


def rank(x: Field) -> Field:
    """Процентильный ранг по строке, в диапазоне (0, 1]; ячейки с NaN остаются NaN.

    Ранжируются только непустые значения строки, поэтому отсутствие данных по одному
    инструменту не сдвигает ранги остальных. Это ключевое отличие от предыдущей версии.
    """
    out = np.full_like(x, np.nan)
    for t in range(x.shape[0]):
        row = x[t]
        present = ~np.isnan(row)
        n = int(present.sum())
        if n == 0:
            continue
        out[t, present] = _avg_rank(row[present]) / n
    return out


def scale(x: Field, a: float = 1.0) -> Field:
    """Масштабирует каждую строку так, чтобы Σ|x| = a. Ячейки с NaN остаются NaN."""
    with np.errstate(divide="ignore", invalid="ignore"):
        norm = np.nansum(np.abs(x), axis=1, keepdims=True)
        return cast(Field, x * a / norm)


def indneutralize(x: Field, groups: NDArray[np.object_]) -> Field:
    """Вычитает среднее группы из x внутри каждой строки; учитывает NaN.

    groups — вектор меток групп длины N: секторы, где неизвестный сектор ""
    образует отдельную группу. Среднее группы считается без NaN, а ячейки с NaN
    остаются NaN.
    """
    out = x.copy()
    with warnings.catch_warnings():
        # Если в строке вся группа состоит из NaN, результатом будет NaN
        # nanmean предупреждает об этом.
        warnings.simplefilter("ignore", RuntimeWarning)
        for g in np.unique(groups):
            cols = np.flatnonzero(groups == g)
            sub = x[:, cols]
            out[:, cols] = sub - np.nanmean(sub, axis=1, keepdims=True)
    return out


def delay(x: Field, d: float) -> Field:
    """Значение x d дней назад: строки сдвигаются вниз, прогрев заполняется NaN."""
    dd = _window(d)
    out = np.full_like(x, np.nan)
    if dd <= 0:
        return x.copy()
    if dd < x.shape[0]:
        out[dd:] = x[:-dd]
    return out


def delta(x: Field, d: float) -> Field:
    """Сегодняшнее x минус x d дней назад."""
    return x - delay(x, d)


def ts_sum(x: Field, d: float) -> Field:
    return _trailing(x, _window(d), lambda w: w.sum(axis=-1))


def product(x: Field, d: float) -> Field:
    return _trailing(x, _window(d), lambda w: w.prod(axis=-1))


def stddev(x: Field, d: float) -> Field:
    """Выборочное стандартное отклонение по скользящему окну: ddof=1, как в pandas rolling."""
    with np.errstate(invalid="ignore", divide="ignore"):
        return _trailing(x, _window(d), lambda w: w.std(axis=-1, ddof=1))


def ts_min(x: Field, d: float) -> Field:
    return _trailing(x, _window(d), lambda w: w.min(axis=-1))


def ts_max(x: Field, d: float) -> Field:
    return _trailing(x, _window(d), lambda w: w.max(axis=-1))


def _ts_arg(x: Field, d: float, which: Callable[[NDArray[np.float64]], NDArray[np.intp]]) -> Field:
    """Общая часть для ts_argmax/ts_argmin: сколько дней назад был экстремум; сегодня = 0."""
    dd = _window(d)
    out = np.full_like(x, np.nan)
    if dd <= 0 or dd > x.shape[0]:
        return out
    w = _windows(x, dd)
    nan_window = np.isnan(w).any(axis=-1)
    days_ago = (dd - 1) - which(w)  # окно идёт от старого к новому, поэтому новый день = 0
    out[dd - 1 :] = np.where(nan_window, np.nan, days_ago.astype(np.float64))
    return out


def ts_argmax(x: Field, d: float) -> Field:
    """Сколько дней назад был максимум за последние d дней; сегодня = 0."""
    return _ts_arg(x, d, lambda w: np.argmax(w, axis=-1))


def ts_argmin(x: Field, d: float) -> Field:
    """Сколько дней назад был минимум за последние d дней; сегодня = 0."""
    return _ts_arg(x, d, lambda w: np.argmin(w, axis=-1))


def ts_rank(x: Field, d: float) -> Field:
    """Процентильный ранг сегодняшнего значения среди последних d дней, в диапазоне (0, 1]."""
    dd = _window(d)
    out = np.full_like(x, np.nan)
    if dd <= 0 or dd > x.shape[0]:
        return out
    w = _windows(x, dd)
    today = w[..., -1:]
    less = np.sum(w < today, axis=-1)
    equal = np.sum(w == today, axis=-1)
    avg_rank = less + 0.5 * (equal + 1)
    nan_window = np.isnan(w).any(axis=-1)
    out[dd - 1 :] = np.where(nan_window, np.nan, avg_rank / dd)
    return out


def decay_linear(x: Field, d: float) -> Field:
    """Линейно убывающее взвешенное среднее: веса 1..d от старого к новому, сумма весов 1."""
    dd = _window(d)
    weights = np.arange(1, dd + 1, dtype=np.float64)
    weights /= weights.sum()
    return _trailing(x, dd, lambda w: np.sum(w * weights, axis=-1))


def correlation(x: Field, y: Field, d: float) -> Field:
    """Скользящая корреляция Пирсона между x и y за последние d дней."""
    dd = _window(d)
    out = np.full_like(x, np.nan)
    if dd <= 0 or dd > x.shape[0]:
        return out
    xw, yw = _windows(x, dd), _windows(y, dd)
    xc = xw - xw.mean(axis=-1, keepdims=True)
    yc = yw - yw.mean(axis=-1, keepdims=True)
    cov = (xc * yc).sum(axis=-1)
    denom = np.sqrt((xc**2).sum(axis=-1) * (yc**2).sum(axis=-1))
    # Корреляция Пирсона не определена, если один из рядов постоянен внутри окна
    # и имеет нулевую дисперсию. Проверка max == min выявляет это напрямую
    constant = (xw.max(axis=-1) == xw.min(axis=-1)) | (yw.max(axis=-1) == yw.min(axis=-1))
    with np.errstate(divide="ignore", invalid="ignore"):
        out[dd - 1 :] = np.where(constant, np.nan, cov / denom)
    return out


def covariance(x: Field, y: Field, d: float) -> Field:
    """Скользящая выборочная ковариация (ddof=1) между x и y за последние d дней."""
    dd = _window(d)
    out = np.full_like(x, np.nan)
    if dd <= 0 or dd > x.shape[0]:
        return out
    xw, yw = _windows(x, dd), _windows(y, dd)
    xc = xw - xw.mean(axis=-1, keepdims=True)
    yc = yw - yw.mean(axis=-1, keepdims=True)
    with np.errstate(divide="ignore", invalid="ignore"):
        out[dd - 1 :] = (xc * yc).sum(axis=-1) / (dd - 1)
    return out


def trailing_mean(x: Field, d: int) -> Field:
    """Среднее за последние d дней: примитив для adv, который считается в context.py."""
    return _trailing(x, d, lambda w: w.mean(axis=-1))


def minimum(x: Field, y: Value) -> Field:
    """min(x, y): поэлементно, если y — Field; иначе ts-min по окну y."""
    if _is_field(y):
        with np.errstate(invalid="ignore"):
            return np.minimum(x, y)
    return ts_min(x, float(y))


def maximum(x: Field, y: Value) -> Field:
    """max(x, y): поэлементно, если y — Field; иначе ts-max по окну y."""
    if _is_field(y):
        with np.errstate(invalid="ignore"):
            return np.maximum(x, y)
    return ts_max(x, float(y))


TABLE: dict[str, Callable[..., Value]] = {
    "abs": absolute,
    "log": log,
    "sign": sign,
    "signedpower": signedpower,
    "rank": rank,
    "scale": scale,
    "min": minimum,
    "max": maximum,
    "delay": delay,
    "delta": delta,
    "sum": ts_sum,
    "product": product,
    "stddev": stddev,
    "ts_min": ts_min,
    "ts_max": ts_max,
    "ts_argmax": ts_argmax,
    "ts_argmin": ts_argmin,
    "ts_rank": ts_rank,
    "decay_linear": decay_linear,
    "correlation": correlation,
    "covariance": covariance,
}
