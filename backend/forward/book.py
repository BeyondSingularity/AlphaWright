"""Счет режима replay: внутренняя книга учета денежных средств и целочисленных позиций.

В режиме replay нельзя использовать брокера: sandbox исполняет заявки по текущим
рыночным ценам, а не по исторической цене на 10:05 (см. docs/FORWARD.md).
Поэтому режим ведет собственную книгу учета и самостоятельно рассчитывает
исполнение сделок по архивной цене.

Это дискретный аналог учета весов из бэктеста: реальные денежные средства,
целые лоты, комиссия по каждой сделке и стоимость переноса коротких позиций.
В режиме **live** эту роль выполняет реальный учебный счет sandbox.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import cast

import numpy as np
from numpy.typing import NDArray


@dataclass
class Book:
    """Денежные средства и вектор позиций в целых лотах, длины ``N``.

    Отрицательное значение позиции означает короткую позицию.

    ``lots`` и ``lot_sizes`` — массивы длины ``N``, соответствующие набору
    инструментов. У каждого инструмента свой размер лота, то есть количество
    акций в одном лоте, как это задано на Московской бирже.
    """

    cash: float
    lots: NDArray[np.int64]
    lot_sizes: NDArray[np.int64]

    @classmethod
    def empty(cls, capital: float, lot_sizes: NDArray[np.int64]) -> Book:
        """Книга учета без открытых позиций: весь капитал ``capital`` находится в рублях,
        а набор инструментов использует указанные размеры лотов.
        """
        return cls(cash=capital, lots=np.zeros(len(lot_sizes), dtype=np.int64), lot_sizes=lot_sizes)

    def _position_value(self, prices: NDArray[np.float64]) -> NDArray[np.float64]:
        return cast(NDArray[np.float64], self.lots * self.lot_sizes * np.nan_to_num(prices))

    def value(self, prices: NDArray[np.float64]) -> float:
        """Полная стоимость книги учета: денежные средства плюс рыночная стоимость всех позиций."""
        return self.cash + float(np.sum(self._position_value(prices)))

    def short_notional(self, prices: NDArray[np.float64]) -> float:
        """Совокупная стоимость коротких позиций, положительным числом, для расчета платы."""
        return float(-np.sum(np.minimum(self._position_value(prices), 0.0)))

    def apply_fills(
        self, orders: NDArray[np.int64], prices: NDArray[np.float64], fee_rate: float
    ) -> float:
        """Исполнить ``orders`` по ценам ``prices``, списать комиссию и обновить деньги и позиции.

        ``traded`` — стоимость сделок со знаком: покупки уменьшают денежные средства,
        а продажи и открытие коротких позиций увеличивают их. Комиссия равна ``fee_rate``
        от общего оборота по сделкам. Метод возвращает сумму уплаченной комиссии.
        """
        traded = orders * self.lot_sizes * np.nan_to_num(prices)
        commission = fee_rate * float(np.sum(np.abs(traded)))
        self.cash -= float(np.sum(traded)) + commission
        self.lots = self.lots + orders
        return commission

    def charge(self, amount: float) -> None:
        """Списать стоимость удержания позиции, например плату за перенос короткой позиции,
        напрямую из денежных средств."""
        self.cash -= amount
