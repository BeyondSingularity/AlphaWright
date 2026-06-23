"""Модульные тесты клиента sandbox-брокера: SDK подменен, сеть не используется.

Настоящий полный сценарий sandbox требует токен и открытый рынок, потому что заявки
исполняются по текущему стакану. Поэтому сквозная проверка находится в интеграционном
наборе тестов, который пропускается при недоступности внешнего API. Здесь проверяются
построение запросов и декодирование ответов на вручную собранной заглушке
``services.sandbox``.
"""

from __future__ import annotations

import contextlib
from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any

import pytest
from t_tech.invest.grpc.orders import OrderDirection, OrderExecutionReportStatus, OrderType

from backend.data.tinvest.client import TinvestClient, TinvestConfig
from backend.data.tinvest.sandbox import SandboxClient
from tests.data.helpers import quotation


class FakeSandbox:
    """Записывает полученные запросы и возвращает подготовленные ответы."""

    def __init__(
        self, *, account_id: str = "acc-1", portfolio: object = None, order: object = None
    ) -> None:
        self._account_id = account_id
        self._portfolio = portfolio
        self._order = order
        self.orders: list[Any] = []
        self.pay_ins: list[Any] = []

    def open_sandbox_account(self, _request: object) -> SimpleNamespace:
        return SimpleNamespace(account_id=self._account_id)

    def sandbox_pay_in(self, request: object) -> SimpleNamespace:
        self.pay_ins.append(request)
        return SimpleNamespace(balance=quotation(0))

    def close_sandbox_account(self, _request: object) -> SimpleNamespace:
        return SimpleNamespace()

    def get_sandbox_portfolio(self, _request: object) -> object:
        return self._portfolio

    def post_sandbox_order(self, request: object) -> object:
        self.orders.append(request)
        return self._order


def _bind(client: TinvestClient, sandbox: FakeSandbox, monkeypatch: pytest.MonkeyPatch) -> None:
    services = SimpleNamespace(sandbox=sandbox)

    @contextlib.contextmanager
    def _connect() -> Iterator[SimpleNamespace]:
        yield services

    monkeypatch.setattr(client, "connect", _connect)


def _client() -> TinvestClient:
    return TinvestClient(TinvestConfig(token="test-token"))


def test_open_account_and_pay_in(monkeypatch: pytest.MonkeyPatch) -> None:
    sandbox = FakeSandbox(account_id="acc-42")
    client = _client()
    _bind(client, sandbox, monkeypatch)
    broker = SandboxClient(client)

    assert broker.open_account("forward-test") == "acc-42"

    broker.pay_in("acc-42", 1_000_000.0)
    assert sandbox.pay_ins[0].amount.units == 1_000_000
    assert sandbox.pay_ins[0].account_id == "acc-42"


def test_portfolio_decodes_positions_and_excludes_cash(monkeypatch: pytest.MonkeyPatch) -> None:
    portfolio = SimpleNamespace(
        positions=[
            SimpleNamespace(
                instrument_type="share",
                figi="figi-sber",
                quantity_lots=quotation(2),
                quantity=quotation(20),
                current_price=quotation(100.0),
            ),
            SimpleNamespace(  # the cash leg — must not become a Holding
                instrument_type="currency",
                figi="figi-rub",
                quantity_lots=quotation(500_000),
                quantity=quotation(500_000),
                current_price=quotation(1.0),
            ),
        ],
        total_amount_portfolio=quotation(1_000_000.0),
        total_amount_currencies=quotation(500_000.0),
    )
    client = _client()
    _bind(client, FakeSandbox(portfolio=portfolio), monkeypatch)

    result = SandboxClient(client).portfolio("acc-1")

    assert result.total_value == 1_000_000.0
    assert result.cash == 500_000.0
    assert set(result.positions) == {"figi-sber"}
    sber = result.positions["figi-sber"]
    assert (sber.lots, sber.shares, sber.price) == (2.0, 20.0, 100.0)
    assert sber.value == 2_000.0


@pytest.mark.parametrize(
    ("lots", "expected_direction", "expected_qty"),
    [
        (3, OrderDirection.ORDER_DIRECTION_BUY, 3),
        (-3, OrderDirection.ORDER_DIRECTION_SELL, 3),
    ],
)
def test_place_market_order_maps_direction_and_quantity(
    monkeypatch: pytest.MonkeyPatch,
    lots: int,
    expected_direction: OrderDirection,
    expected_qty: int,
) -> None:
    order = SimpleNamespace(
        order_id="ord-1",
        execution_report_status=int(OrderExecutionReportStatus.EXECUTION_REPORT_STATUS_FILL),
        lots_requested=expected_qty,
        lots_executed=expected_qty,
        executed_order_price=quotation(101.5),
        executed_commission=quotation(4.5),
    )
    sandbox = FakeSandbox(order=order)
    client = _client()
    _bind(client, sandbox, monkeypatch)

    result = SandboxClient(client).place_market_order("acc-1", "figi-sber", lots)

    sent = sandbox.orders[0]
    assert sent.direction == expected_direction
    assert sent.quantity == expected_qty
    assert sent.order_type == OrderType.ORDER_TYPE_MARKET
    assert sent.account_id == "acc-1"
    assert result.is_filled
    assert (result.lots_executed, result.executed_price, result.commission) == (
        expected_qty,
        101.5,
        4.5,
    )


def test_zero_lots_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    client = _client()
    _bind(client, FakeSandbox(), monkeypatch)
    with pytest.raises(ValueError, match="non-zero"):
        SandboxClient(client).place_market_order("acc-1", "figi-sber", 0)
