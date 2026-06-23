"""JSON-совместимая сериализация float- и int-матриц результатов.

В JSON нет NaN/Inf, а наши матрицы могут содержать NaN из-за прогрева оконных
расчетов и пропусков в данных. Поэтому каждое вещественное число проходит через
:func:`finite`, которая заменяет неконечные значения на ``None``. Код используется
сервисами backtest, replay и preview, чтобы сериализация была единообразной.
"""

from __future__ import annotations

import math

import numpy as np
from numpy.typing import NDArray


def finite(x: float) -> float | None:
    """Преобразует неконечное значение (NaN/±Inf) в ``None`` для JSON-сериализации."""
    return float(x) if math.isfinite(x) else None


def vec(arr: NDArray[np.float64]) -> list[float | None]:
    """Преобразует одномерный float-массив в список, заменяя неконечные значения на ``None``."""
    return [finite(v) for v in arr.tolist()]


def mat(arr: NDArray[np.float64]) -> list[list[float | None]]:
    """Преобразует двумерный float-массив во вложенный список, заменяя неконечные значения в None"""
    return [[finite(v) for v in row] for row in arr.tolist()]


def imat(arr: NDArray[np.int64]) -> list[list[int]]:
    """Преобразует двумерный int-массив во вложенный список целых чисел для лотов replay."""
    return [[int(v) for v in row] for row in arr.tolist()]
