"""The warm-up seam: ``evaluate_windowed`` загружает историю, чтобы сигнал был валиден с первого дня

API-уровневый ``FakeLoader`` игнорирует запрошенные даты, поэтому поведение прогрева
проверяется здесь с помощью загрузчика, учитывающего даты. Он возвращает рабочие дни
для любого запрошенного диапазона, что позволяет проверить два факта: запрашивается
дополнительная история, и благодаря ей оконный сигнал становится конечным уже в
первой возвращаемой строке.
"""

from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pandas as pd

from backend.api.services.decision_data import evaluate_windowed
from backend.data.market_data import MarketData
from backend.dsl import compile_formula
from backend.evaluator import evaluate
from backend.evaluator.lookback import warmup_calendar_days

_TICKERS = ("AAA", "BBB", "CCC")


class _DateAwareLoader:
    """Возвращает рабочие дни запрошенного диапазона и записывает диапазон каждого вызова."""

    def __init__(self) -> None:
        self.calls: list[tuple[date, date]] = []

    def load(self, _universe: object, start: date, end: date) -> MarketData:
        self.calls.append((start, end))
        idx = pd.bdate_range(start, end)
        t, n = len(idx), len(_TICKERS)
        # A positive, varied, gap-free series — the only NaN source is operator warm-up.
        close = (
            100.0
            + np.outer(np.arange(t, dtype=np.float64), np.arange(1, n + 1))
            + np.sin(np.arange(t)).reshape(-1, 1)
        )
        return MarketData(
            timestamps=idx,
            tickers=_TICKERS,
            figis=tuple(f"F_{t}" for t in _TICKERS),
            sectors=("financial", "energy", "it"),
            issue_sizes=(1_000_000, 1_000_000, 1_000_000),
            lot_sizes=(1, 1, 1),
            open=close,
            high=close,
            low=close,
            close=close,
            volume=np.full((t, n), 1_000.0),
        )


def test_windowed_formula_is_valid_from_day_one() -> None:
    start, end = date(2023, 3, 1), date(2023, 6, 1)
    loader = _DateAwareLoader()
    ast = compile_formula("delay(close, 5)")  # прогрев 5 дней
    md, signal = evaluate_windowed(loader, ast, "top10_moex", start, end)  # type: ignore[arg-type]

    # Возвращаемое окно начинается с запрошенной даты, а не с расширенной.
    assert md.timestamps[0] == pd.Timestamp(start)
    # При этом сигнал в этой строке уже валиден; обычная загрузка оставила бы NaN.
    assert np.isfinite(signal[0]).all()


def test_extended_range_is_requested_then_sliced_back() -> None:
    start, end = date(2023, 3, 1), date(2023, 6, 1)
    loader = _DateAwareLoader()
    ast = compile_formula("stddev(close, 20)")  # lookback 19
    md, _ = evaluate_windowed(loader, ast, "top10_moex", start, end)  # type: ignore[arg-type]

    requested_start, requested_end = loader.calls[0]
    assert requested_start == start - timedelta(days=warmup_calendar_days(19))
    assert requested_end == end
    assert md.timestamps[-1] <= pd.Timestamp(end)


def test_no_warmup_loads_the_window_unchanged() -> None:
    start, end = date(2023, 3, 1), date(2023, 6, 1)
    loader = _DateAwareLoader()
    ast = compile_formula("rank(close)")  # lookback 0
    md, _ = evaluate_windowed(loader, ast, "top10_moex", start, end)  # type: ignore[arg-type]

    assert loader.calls == [(start, end)]  # no extension
    assert md.timestamps[0] == pd.Timestamp(start)


def test_warmup_matches_a_plain_extended_evaluation() -> None:
    """The sliced signal equals evaluating over the extended range and dropping warm-up."""
    start, end = date(2023, 3, 1), date(2023, 6, 1)
    loader = _DateAwareLoader()
    ast = compile_formula("delta(close, 7)")
    md, signal = evaluate_windowed(loader, ast, "top10_moex", start, end)  # type: ignore[arg-type]

    extended_start = start - timedelta(days=warmup_calendar_days(7))
    md_ext = _DateAwareLoader().load(None, extended_start, end)
    signal_ext = evaluate(ast, md_ext)
    cut = int(md_ext.timestamps.searchsorted(pd.Timestamp(start)))
    np.testing.assert_array_equal(signal, signal_ext[cut:])
    assert md.timestamps.equals(md_ext.timestamps[cut:])
