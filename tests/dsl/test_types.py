"""Тесты проверки типов: вывод типов, broadcasting, Boolean<:Number и ошибки."""

from __future__ import annotations

import pytest

from backend.dsl import type_of
from backend.dsl.errors import DslTypeError
from backend.dsl.signatures import (
    FIELD_BOOLEAN,
    FIELD_NUMBER,
    SCALAR_BOOLEAN,
    SCALAR_INDCLASS,
    SCALAR_NUMBER,
)


# --- вывод типов и broadcasting ---------------------------------------------
def test_leaf_types() -> None:
    assert type_of("close") == FIELD_NUMBER
    assert type_of("1") == SCALAR_NUMBER
    assert type_of("adv30") == FIELD_NUMBER
    assert type_of("IndClass.sector") == SCALAR_INDCLASS


def test_arithmetic_broadcasts_shape() -> None:
    assert type_of("close + 1") == FIELD_NUMBER  # Field + Scalar -> Field
    assert type_of("1 + 2") == SCALAR_NUMBER  # Scalar + Scalar -> Scalar


def test_comparison_yields_boolean() -> None:
    assert type_of("close < open") == FIELD_BOOLEAN
    assert type_of("1 < 2") == SCALAR_BOOLEAN


# --- подтип Boolean <: Number -----------------------------------------------
def test_boolean_widens_into_arithmetic() -> None:
    # идиома (cmp) * -1 из 8 альфа-факторов корпуса
    assert type_of("(close < open) * -1") == FIELD_NUMBER


def test_condition_must_be_boolean_no_narrowing() -> None:
    assert type_of("(close > open) ? high : low") == FIELD_NUMBER
    with pytest.raises(DslTypeError):
        type_of("close ? high : low")  # Number не является Boolean


def test_logical_requires_booleans() -> None:
    assert type_of("(close > open) || (close < low)") == FIELD_BOOLEAN
    with pytest.raises(DslTypeError):
        type_of("close || open")


# --- сигнатуры операторов ----------------------------------------------------
def test_abs_preserves_shape() -> None:
    assert type_of("abs(close)") == FIELD_NUMBER
    assert type_of("abs(1)") == SCALAR_NUMBER


def test_window_arg_must_be_scalar() -> None:
    assert type_of("delay(close, 5)") == FIELD_NUMBER
    with pytest.raises(DslTypeError):
        type_of("delay(close, volume)")


def test_indneutralize_group_must_be_indclass() -> None:
    assert type_of("indneutralize(close, IndClass.sector)") == FIELD_NUMBER
    with pytest.raises(DslTypeError):
        type_of("indneutralize(close, 5)")
    with pytest.raises(DslTypeError):
        type_of("indneutralize(close, close)")


def test_min_max_overloaded_on_second_arg() -> None:
    assert type_of("min(rank(close), rank(open))") == FIELD_NUMBER  # поэлементно
    assert type_of("min(close, 5)") == FIELD_NUMBER  # временное окно


def test_signedpower_exponent_may_be_field_or_scalar() -> None:
    assert type_of("signedpower(close, 2)") == FIELD_NUMBER
    assert type_of("signedpower(close, delta(close, 2))") == FIELD_NUMBER


def test_correlation_last_arg_must_be_scalar() -> None:
    assert type_of("correlation(close, open, 5)") == FIELD_NUMBER
    with pytest.raises(DslTypeError):
        type_of("correlation(close, open, volume)")


# --- сообщения об ошибках ---------------------------------------------------
def test_unknown_symbols_and_arity() -> None:
    with pytest.raises(DslTypeError, match="unknown input"):
        type_of("rank(foobar)")
    with pytest.raises(DslTypeError, match="unknown operator"):
        type_of("frobnicate(close)")
    with pytest.raises(DslTypeError, match="argument"):
        type_of("delay(close)")


def test_type_error_carries_position() -> None:
    with pytest.raises(DslTypeError) as exc:
        type_of("close ? high : low")
    assert exc.value.pos is not None
    assert exc.value.pos.line == 1
