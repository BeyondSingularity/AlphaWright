"""Unit-тесты книги replay: денежные средства и позиции в целых лотах."""

from __future__ import annotations

import numpy as np

from backend.forward.book import Book

_LOTS = np.array([1, 1], dtype=np.int64)
_PRICES = np.array([1000.0, 2000.0])


def test_empty_book_is_all_cash() -> None:
    book = Book.empty(1_000_000.0, _LOTS)
    assert book.value(_PRICES) == 1_000_000.0
    assert book.short_notional(_PRICES) == 0.0


def test_buy_spends_cash_plus_commission() -> None:
    book = Book.empty(1_000_000.0, _LOTS)
    commission = book.apply_fills(np.array([100, 0], dtype=np.int64), _PRICES, fee_rate=0.003)
    assert commission == 300.0  # 0.003 × 100 lots × 1000
    assert book.cash == 1_000_000.0 - 100_000.0 - 300.0
    assert book.lots.tolist() == [100, 0]
    assert book.value(_PRICES) == 999_700.0  # ровно на размер комиссии ниже


def test_short_receives_proceeds_and_registers_short_notional() -> None:
    book = Book.empty(1_000_000.0, _LOTS)
    commission = book.apply_fills(np.array([0, -50], dtype=np.int64), _PRICES, fee_rate=0.003)
    assert commission == 300.0  # 0.003 × 50 lots × 2000
    assert book.cash == 1_000_000.0 + 100_000.0 - 300.0
    assert book.lots.tolist() == [0, -50]
    assert book.short_notional(_PRICES) == 100_000.0
    assert book.value(_PRICES) == 999_700.0


def test_charge_debits_cash() -> None:
    book = Book.empty(1_000_000.0, _LOTS)
    book.charge(375.0)
    assert book.cash == 999_625.0
