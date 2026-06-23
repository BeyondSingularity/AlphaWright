"""Unit-тесты шага live forward-теста: синтетический загрузчик и fake sandbox."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date

import numpy as np
import pandas as pd

from backend.data.market_data import MarketData
from backend.data.tinvest.sandbox import Holding, OrderResult, Portfolio
from backend.forward.live import StepSnapshot, execute_forward_step


def _md(close_last: Sequence[float], tickers: Sequence[str]) -> MarketData:
    close = np.array([[c * 0.9 for c in close_last], list(close_last)], dtype=np.float64)
    return MarketData(
        timestamps=pd.bdate_range("2024-01-01", periods=2),
        tickers=tuple(tickers),
        figis=tuple(f"figi-{t}" for t in tickers),
        sectors=tuple("" for _ in tickers),
        issue_sizes=tuple(0 for _ in tickers),
        lot_sizes=tuple(1 for _ in tickers),
        open=close,
        high=close,
        low=close,
        close=close,
        volume=close,
    )


class _FakeLoader:
    def __init__(self, md: MarketData) -> None:
        self._md = md

    def load(self, _universe: object, _start: object, _end: object) -> MarketData:
        return self._md


class _FakeSandbox:
    """Записывает выставленные заявки и отражает их в портфеле."""

    def __init__(self, total_value: float) -> None:
        self._total = total_value
        self._lots: dict[str, int] = {}
        self.calls: list[tuple[str, int]] = []

    def portfolio(self, account_id: str) -> Portfolio:
        positions = {
            # shares = lots, потому что размер лота здесь равен 1. При ненулевой
            # цене `value` тоже ненулевой, поэтому его можно проверить в snapshot.
            figi: Holding(figi=figi, lots=float(lots), shares=float(lots), price=10.0)
            for figi, lots in self._lots.items()
            if lots != 0
        }
        return Portfolio(account_id, total_value=self._total, cash=self._total, positions=positions)

    def place_market_order(
        self, _account_id: str, instrument_id: str, lots: int, *, order_id: str | None = None
    ) -> OrderResult:
        self.calls.append((instrument_id, lots))
        self._lots[instrument_id] = self._lots.get(instrument_id, 0) + lots
        return OrderResult("ord", 1, abs(lots), abs(lots), 0.0, 0.0)


def _run(sandbox: _FakeSandbox) -> StepSnapshot:
    md = _md([100.0, 200.0], ["SBER", "GAZP"])
    return execute_forward_step(
        "close",
        ["SBER", "GAZP"],
        loader=_FakeLoader(md),  # type: ignore[arg-type]
        sandbox=sandbox,  # type: ignore[arg-type]
        account_id="acc-1",
        today=date(2024, 1, 10),
        aggressiveness=1.0,
        cap=None,
    )


def test_step_computes_orders_and_places_sells_first() -> None:
    # signal = close; последняя строка [100, 200] -> веса [-0.5, +0.5]
    # при книге 1 млн -> short SBER на 5000 лотов, покупка GAZP на 2500 лотов.
    sandbox = _FakeSandbox(1_000_000.0)
    snapshot = _run(sandbox)

    assert snapshot.orders == {"SBER": -5000, "GAZP": 2500}
    assert sandbox.calls == [("figi-SBER", -5000), ("figi-GAZP", 2500)]  # продажи перед покупками


def test_step_snapshot_reflects_resulting_positions() -> None:
    sandbox = _FakeSandbox(1_000_000.0)
    snapshot = _run(sandbox)
    assert snapshot.positions == {
        "SBER": {"lots": -5000, "value": -50000.0},  # value = lots × 10, цена из заглушки
        "GAZP": {"lots": 2500, "value": 25000.0},
    }
    assert snapshot.portfolio_value == 1_000_000.0
