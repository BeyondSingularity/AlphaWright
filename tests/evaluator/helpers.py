"""Построители синтетических ``MarketData`` для тестов вычислителя.

Без сети и слоя данных: только вручную заданные или детерминированно сгенерированные
матрицы T×N, которые напрямую передаются в ``MarketData``. Это позволяет проверять
вычислитель изолированно.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from numpy.typing import NDArray

from backend.data.market_data import MarketData

_SECTORS = ("energy", "financial", "it", "materials")


def make_market_data(
    close: NDArray[np.float64],
    *,
    open_: NDArray[np.float64] | None = None,
    high: NDArray[np.float64] | None = None,
    low: NDArray[np.float64] | None = None,
    volume: NDArray[np.float64] | None = None,
    sectors: tuple[str, ...] | None = None,
    issue_sizes: tuple[int, ...] | None = None,
    lot_sizes: tuple[int, ...] | None = None,
    tickers: tuple[str, ...] | None = None,
) -> MarketData:
    """Создает ``MarketData`` из матрицы close, разумно заполняя остальные поля по умолчанию."""
    close = np.asarray(close, dtype=np.float64)
    t, n = close.shape
    open_ = close if open_ is None else np.asarray(open_, dtype=np.float64)
    high = close if high is None else np.asarray(high, dtype=np.float64)
    low = close if low is None else np.asarray(low, dtype=np.float64)
    volume = np.ones((t, n)) if volume is None else np.asarray(volume, dtype=np.float64)
    tickers = tickers or tuple(f"S{i}" for i in range(n))
    sectors = sectors or tuple(_SECTORS[i % len(_SECTORS)] for i in range(n))
    issue_sizes = issue_sizes or tuple(1_000_000 for _ in range(n))
    lot_sizes = lot_sizes or tuple(1 for _ in range(n))
    return MarketData(
        timestamps=pd.bdate_range("2020-01-01", periods=t),
        tickers=tickers,
        figis=tuple(f"F_{ticker}" for ticker in tickers),
        sectors=sectors,
        issue_sizes=issue_sizes,
        lot_sizes=lot_sizes,
        open=open_,
        high=high,
        low=low,
        close=close,
        volume=volume,
    )


def random_market_data(
    t: int, n: int, *, seed: int = 0, lot_sizes: tuple[int, ...] | None = None
) -> MarketData:
    """Seeded, positive, realistic-ish OHLCV (geometric walk) for integration tests."""
    rng = np.random.default_rng(seed)
    close = 100.0 * np.exp(np.cumsum(rng.normal(0.0, 0.02, size=(t, n)), axis=0))
    span = rng.uniform(0.0, 0.03, size=(t, n))
    high = close * (1.0 + span)
    low = close * (1.0 - span)
    open_ = low + (high - low) * rng.uniform(0.0, 1.0, size=(t, n))
    volume = rng.integers(1_000, 100_000, size=(t, n)).astype(np.float64)
    if lot_sizes is None:
        lot_sizes = tuple(int(x) for x in rng.choice([1, 10, 100], size=n))
    return make_market_data(
        close, open_=open_, high=high, low=low, volume=volume, lot_sizes=lot_sizes
    )
