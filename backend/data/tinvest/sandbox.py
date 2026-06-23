"""Sandbox-брокер: операции записи в слое данных — счета, заявки и портфель.

До этого слой данных только **читал** рыночную историю: свечи и инструменты.
Для live forward-test требуется выполнять действия: открывать учебный счет
в T-Invest **sandbox**, выставлять реальные заявки и читать получившиеся позиции.
Этот модуль является единственной точкой, через которую остальной код обращается
к брокерскому API счетов.

Sandbox — это моделируемый счет на **текущем** рынке. Рыночная заявка исполняется
по актуальному стакану и текущей цене; принудительно исполнить ее по исторической
цене нельзя. Поэтому replay не проходит через брокера: он самостоятельно оценивает
цены исполнения по архиву минутных данных. Sandbox имеет смысл только при движении
вперед во времени, то есть в live forward-test.

Количество задается в **лотах**, как в API брокера. Знаковое значение ``lots`` в
:meth:`SandboxClient.place_market_order` означает покупку при ``> 0`` и продажу
при ``< 0``. Цены и денежные значения преобразуются из типов SDK ``Quotation`` /
``MoneyValue`` (units + billionths) в обычные ``float``. Во всем модуле
предполагается валюта RUB.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from t_tech.invest.grpc.common import MoneyValue
from t_tech.invest.grpc.operations import PortfolioRequest
from t_tech.invest.grpc.orders import (
    OrderDirection,
    OrderExecutionReportStatus,
    OrderType,
    PostOrderRequest,
)
from t_tech.invest.grpc.sandbox import (
    CloseSandboxAccountRequest,
    OpenSandboxAccountRequest,
    SandboxPayInRequest,
)

from backend.data.tinvest._common import to_float
from backend.data.tinvest.client import TinvestClient


def _money(amount: float, currency: str = "rub") -> MoneyValue:
    """Кодирует сумму в рублях из ``float`` в тип SDK ``MoneyValue``."""
    units = int(amount)
    nano = int(round((amount - units) * 1e9))
    return MoneyValue(currency=currency, units=units, nano=nano)


@dataclass(frozen=True)
class Holding:
    """Позиция по одному инструменту в sandbox-счете; во внешних структурах ключом служит FIGI."""

    figi: str
    lots: float
    shares: float
    price: float

    @property
    def value(self) -> float:
        return self.shares * self.price


@dataclass(frozen=True)
class Portfolio:
    """Снимок sandbox-счета: общая стоимость, свободные деньги и открытые позиции.

    ``total_value`` задает масштаб капитала для live-ребалансировки. Значение
    меняется вместе с ценами, поэтому портфель автоматически масштабируется.
    ``positions`` индексируется по **FIGI**, как ось universe/MarketData.
    Денежная часть не включается в позиции и возвращается отдельно как ``cash``.
    """

    account_id: str
    total_value: float
    cash: float
    positions: dict[str, Holding]


@dataclass(frozen=True)
class OrderResult:
    """Результат отправки рыночной заявки; состояние портфеля остается основным источником истины"""

    order_id: str
    status: int  # значение OrderExecutionReportStatus
    lots_requested: int
    lots_executed: int
    executed_price: float
    commission: float

    @property
    def is_filled(self) -> bool:
        return self.status == int(OrderExecutionReportStatus.EXECUTION_REPORT_STATUS_FILL)


class SandboxClient:
    """Операции со счетами, заявками и портфелем в T-Invest sandbox."""

    def __init__(self, client: TinvestClient) -> None:
        self._client = client

    def open_account(self, name: str | None = None) -> str:
        """Регистрирует новый sandbox-счет и возвращает его id."""
        request = OpenSandboxAccountRequest(name=name) if name else OpenSandboxAccountRequest()
        with self._client.connect() as services:
            return services.sandbox.open_sandbox_account(request).account_id

    def pay_in(self, account_id: str, amount: float) -> None:
        """Пополняет ``account_id`` на ``amount`` рублей начального капитала."""
        with self._client.connect() as services:
            services.sandbox.sandbox_pay_in(
                SandboxPayInRequest(account_id=account_id, amount=_money(amount))
            )

    def close_account(self, account_id: str) -> None:
        with self._client.connect() as services:
            services.sandbox.close_sandbox_account(
                CloseSandboxAccountRequest(account_id=account_id)
            )

    def portfolio(self, account_id: str) -> Portfolio:
        """Читает текущие позиции, свободные деньги и общую стоимость счета."""
        with self._client.connect() as services:
            response = services.sandbox.get_sandbox_portfolio(
                PortfolioRequest(account_id=account_id)
            )
        positions: dict[str, Holding] = {}
        for position in response.positions:
            if position.instrument_type == "currency":
                continue  # Денежная позиция берется из total_amount_currencies
            positions[position.figi] = Holding(
                figi=position.figi,
                lots=to_float(position.quantity_lots),
                shares=to_float(position.quantity),
                price=to_float(position.current_price),
            )
        return Portfolio(
            account_id=account_id,
            total_value=to_float(response.total_amount_portfolio),
            cash=to_float(response.total_amount_currencies),
            positions=positions,
        )

    def place_market_order(
        self,
        account_id: str,
        instrument_id: str,
        lots: int,
        *,
        order_id: str | None = None,
    ) -> OrderResult:
        """Выставляет рыночную заявку на ``lots`` лотов по ``instrument_id``.

        Положительное значение ``lots`` означает покупку, отрицательное — продажу.
        ``instrument_id`` может быть FIGI или uid инструмента. ``order_id`` — ключ
        идемпотентности у брокера; если он не передан, используется новый UUID.
        Live-шаг каждый раз заново вычисляет сделку как разницу до целевого портфеля,
        поэтому отдельное устранение дублей здесь не требуется.
        """
        if lots == 0:
            raise ValueError("lots must be non-zero")
        direction = (
            OrderDirection.ORDER_DIRECTION_BUY if lots > 0 else OrderDirection.ORDER_DIRECTION_SELL
        )
        request = PostOrderRequest(
            instrument_id=instrument_id,
            quantity=abs(lots),
            direction=direction,
            account_id=account_id,
            order_type=OrderType.ORDER_TYPE_MARKET,
            order_id=order_id or str(uuid.uuid4()),
        )
        with self._client.connect() as services:
            response = services.sandbox.post_sandbox_order(request)
        return OrderResult(
            order_id=response.order_id,
            status=int(response.execution_report_status),
            lots_requested=int(response.lots_requested),
            lots_executed=int(response.lots_executed),
            executed_price=to_float(response.executed_order_price),
            commission=to_float(response.executed_commission),
        )
