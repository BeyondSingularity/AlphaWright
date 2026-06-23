"""Unit-тесты отдельных операторов: соглашения и граничные случаи с NaN на вручную заданных входах.

Эти тесты напрямую фиксируют ключевые семантические решения
на небольших матрицах, независимо от обхода AST. Поэтому расхождение в соглашениях
сразу приводит к явному падению тестов.
"""

from __future__ import annotations

import numpy as np

from backend.evaluator import operators as ops


def _col(values: list[float]) -> np.ndarray:
    """Столбец одного инструмента (N=1) для операторов временных рядов."""
    return np.asarray(values, dtype=np.float64).reshape(-1, 1)


# --- сдвиг и окна временных рядов -------------------------------------------


def test_delay_shifts_down_with_warmup_nan() -> None:
    x = _col([1, 2, 3, 4])
    np.testing.assert_array_equal(ops.delay(x, 1).ravel(), [np.nan, 1, 2, 3])
    np.testing.assert_array_equal(ops.delay(x, 2).ravel(), [np.nan, np.nan, 1, 2])


def test_delta_is_today_minus_d_days_ago() -> None:
    x = _col([1, 2, 4, 7])
    np.testing.assert_array_equal(ops.delta(x, 1).ravel(), [np.nan, 1, 2, 3])


def test_trailing_sum_warmup_and_nan_propagation() -> None:
    x = _col([1, 2, np.nan, 4, 5])
    # window 2: a NaN anywhere in the window poisons that window (full clean window).
    np.testing.assert_array_equal(ops.ts_sum(x, 2).ravel(), [np.nan, 3, np.nan, np.nan, 9])


def test_window_floors_non_integer() -> None:
    x = _col([1, 2, 3, 4, 5])
    # 2.9 -> floor 2: same as a window of 2.
    np.testing.assert_array_equal(ops.ts_sum(x, 2.9).ravel(), ops.ts_sum(x, 2).ravel())


def test_ts_min_max() -> None:
    x = _col([3, 1, 4, 1, 5])
    np.testing.assert_array_equal(ops.ts_min(x, 3).ravel(), [np.nan, np.nan, 1, 1, 1])
    np.testing.assert_array_equal(ops.ts_max(x, 3).ravel(), [np.nan, np.nan, 4, 4, 5])


def test_ts_argmax_is_days_ago_today_zero() -> None:
    # window oldest->newest [1,3,2,5,4]; max 5 is one day before today -> days_ago 1.
    x = _col([1, 3, 2, 5, 4])
    assert ops.ts_argmax(x, 5).ravel()[-1] == 1
    # min 1 is the oldest of the window -> 4 days ago.
    assert ops.ts_argmin(x, 5).ravel()[-1] == 4


def test_ts_rank_is_percentile_of_today() -> None:
    # last value 4 ranks 4th of [1,3,2,5,4] -> 4/5 = 0.8.
    x = _col([1, 3, 2, 5, 4])
    assert ops.ts_rank(x, 5).ravel()[-1] == 0.8


def test_decay_linear_weights_recent_heaviest() -> None:
    # window 3, weights 1,2,3 (oldest..newest)/6. [0,0,3] -> 9/6 = 1.5.
    x = _col([0, 0, 3])
    assert ops.decay_linear(x, 3).ravel()[-1] == 1.5
    # flat series is unchanged by a normalized weighted mean.
    assert ops.decay_linear(_col([2, 2, 2]), 3).ravel()[-1] == 2.0


def test_correlation_perfect_and_inverse() -> None:
    x = _col([1, 2, 3, 4, 5])
    y_pos = 2 * x + 1  # perfectly correlated
    y_neg = -x  # perfectly anti-correlated
    assert np.isclose(ops.correlation(x, y_pos, 5).ravel()[-1], 1.0)
    assert np.isclose(ops.correlation(x, y_neg, 5).ravel()[-1], -1.0)


def test_stddev_and_covariance_are_sample_ddof1() -> None:
    x = _col([1, 2, 3, 4])
    assert np.isclose(ops.stddev(x, 4).ravel()[-1], np.std([1, 2, 3, 4], ddof=1))
    cov = ops.covariance(x, 2 * x, 4).ravel()[-1]
    assert np.isclose(cov, np.cov([1, 2, 3, 4], [2, 4, 6, 8], ddof=1)[0, 1])


# --- перегруженные min/max ---------------------------------------------------


def test_min_max_dispatch_on_second_arg() -> None:
    x = _col([3, 1, 4, 1, 5])
    other = _col([2, 2, 2, 2, 2])
    # Field 2nd arg -> element-wise.
    np.testing.assert_array_equal(ops.minimum(x, other).ravel(), [2, 1, 2, 1, 2])
    np.testing.assert_array_equal(ops.maximum(x, other).ravel(), [3, 2, 4, 2, 5])
    # scalar 2nd arg -> time-series over the window.
    np.testing.assert_array_equal(ops.minimum(x, 3.0).ravel(), ops.ts_min(x, 3).ravel())


# --- поэлементные операторы --------------------------------------------------


def test_signedpower_preserves_sign() -> None:
    x = np.array([[-2.0, 2.0, -3.0]])
    np.testing.assert_array_equal(ops.signedpower(x, 2.0), [[-4.0, 4.0, -9.0]])


def test_division_by_zero_is_inf_not_raise() -> None:
    out = ops.binary("/", np.array([[1.0, 1.0]]), np.array([[0.0, 2.0]]))
    np.testing.assert_array_equal(out, [[np.inf, 0.5]])


# --- сравнения, логические операции и тернарный оператор с распространением NaN ---


def test_comparison_is_zero_one_and_propagates_nan() -> None:
    a = np.array([[1.0, 5.0, np.nan]])
    b = np.array([[2.0, 2.0, 2.0]])
    np.testing.assert_array_equal(ops.compare("<", a, b), [[1.0, 0.0, np.nan]])


def test_ternary_nan_condition_yields_nan() -> None:
    cond = np.array([[1.0, 0.0, np.nan]])
    out = ops.ternary(cond, np.array([[10.0, 10.0, 10.0]]), np.array([[20.0, 20.0, 20.0]]))
    np.testing.assert_array_equal(out, [[10.0, 20.0, np.nan]])


def test_logical_or_and_with_nan() -> None:
    a = np.array([[1.0, 0.0, np.nan]])
    b = np.array([[0.0, 0.0, 1.0]])
    np.testing.assert_array_equal(ops.logical("||", a, b), [[1.0, 0.0, np.nan]])
    np.testing.assert_array_equal(ops.logical("&&", a, b), [[0.0, 0.0, np.nan]])


# --- поперечные операторы ----------------------------------------------------


def test_rank_is_percentile_with_average_ties() -> None:
    x = np.array([[10.0, 20.0, 20.0, 40.0]])  # ties at 20
    # ranks 1, 2.5, 2.5, 4 over n=4 -> /4.
    np.testing.assert_allclose(ops.rank(x), [[0.25, 0.625, 0.625, 1.0]])


def test_scale_normalizes_row_abs_sum() -> None:
    x = np.array([[1.0, -3.0, 2.0]])
    scaled = ops.scale(x, 1.0)
    assert np.isclose(np.abs(scaled).sum(), 1.0)
    scaled4 = ops.scale(x, 4.0)
    assert np.isclose(np.abs(scaled4).sum(), 4.0)


def test_indneutralize_demeans_within_groups_nan_aware() -> None:
    # two groups: cols 0,1 -> "a"; col 2 -> "b".
    x = np.array([[1.0, 3.0, 7.0], [2.0, np.nan, 9.0]])
    groups = np.asarray(["a", "a", "b"], dtype=object)
    out = ops.indneutralize(x, groups)
    # row0 group a mean 2 -> -1,+1 ; group b single -> 0.
    np.testing.assert_allclose(out[0], [-1.0, 1.0, 0.0])
    # row1 group a has only col0 present (mean 2) -> 0 ; the NaN cell stays NaN.
    assert np.isclose(out[1, 0], 0.0)
    assert np.isnan(out[1, 1])
