"""
Построение портфеля: долларовая нейтральность,
сумма абсолютных весов 1, ограничение весов и NaN.
"""

from __future__ import annotations

import numpy as np

from backend.portfolio.construction import target_weights


def test_dollar_neutral_and_gross_one_when_uncapped() -> None:
    w = target_weights(np.array([[1.0, 2.0, 3.0, 4.0]]))
    assert np.isclose(w.sum(), 0.0)
    assert np.isclose(np.abs(w).sum(), 1.0)


def test_weights_increase_with_signal() -> None:
    w = target_weights(np.array([[1.0, 2.0, 3.0, 4.0]]))
    assert np.all(np.diff(w[0]) > 0.0)


def test_each_row_is_independent() -> None:
    signal = np.array([[1.0, 2.0, 3.0], [3.0, 2.0, 1.0]])
    w = target_weights(signal)
    # строка 1 является зеркальным отражением строки 0
    np.testing.assert_allclose(w[1], w[0][::-1])


def test_constant_row_is_flat() -> None:
    np.testing.assert_array_equal(target_weights(np.array([[5.0, 5.0, 5.0]]))[0], [0.0, 0.0, 0.0])


def test_nan_cell_is_zero_and_does_not_shift_others() -> None:
    w = target_weights(np.array([[1.0, 2.0, 3.0, np.nan]]))
    assert w[0, 3] == 0.0
    # нейтральность и сумма абсолютных весов выполняются по трем присутствующим инструментам
    assert np.isclose(w[0, :3].sum(), 0.0)
    assert np.isclose(np.abs(w[0, :3]).sum(), 1.0)


def test_all_nan_row_is_zero() -> None:
    np.testing.assert_array_equal(target_weights(np.array([[np.nan, np.nan]]))[0], [0.0, 0.0])


def test_single_present_instrument_is_zero() -> None:
    np.testing.assert_array_equal(target_weights(np.array([[np.nan, 7.0, np.nan]]))[0], [0, 0, 0])


def test_cap_is_exact_when_binding() -> None:
    # сильно перекошенный сигнал: один инструмент получил бы вес намного выше ограничения
    w = target_weights(np.array([[-1.0, -1.0, -1.0, 100.0]]), cap=0.4)
    assert np.all(np.abs(w[0]) <= 0.4 + 1e-12)
    assert np.isclose(w[0, 3], 0.4)  # большой инструмент точно упирается в ограничение


def test_cap_relaxes_gross_below_one_when_binding() -> None:
    w = target_weights(np.array([[-1.0, -1.0, -1.0, 100.0]]), cap=0.4)
    gross = np.abs(w[0]).sum()
    assert gross < 1.0  # срезание убрало часть экспозиции; gross проседает, это задокументировано


def test_cap_none_does_not_clip() -> None:
    w = target_weights(np.array([[-1.0, -1.0, -1.0, 100.0]]), cap=None)
    assert np.abs(w[0]).max() > 0.4  # без ограничения большой инструмент доминирует
    assert np.isclose(np.abs(w[0]).sum(), 1.0)
