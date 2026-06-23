"""Тесты парсера и грамматики: формы токенов, приоритеты, преобразование и синтаксические ошибки."""

from __future__ import annotations

import re

import pytest

from backend.dsl.ast_nodes import (
    AdvInput,
    BinaryOp,
    Call,
    Comparison,
    Expr,
    IndClassRef,
    Input,
    Logical,
    Number,
    Ternary,
    UnaryOp,
)
from backend.dsl.errors import DslParseError
from backend.dsl.parser import parse


def _norepr(node: object) -> str:
    """repr без позиций в исходном тексте, чтобы деревья сравнивались структурно."""
    return re.sub(r", pos=(?:None|SourcePos\([^)]*\))", "", repr(node))


def assert_ast(text: str, expected: Expr) -> None:
    assert _norepr(parse(text)) == _norepr(expected)


# --- литералы ---------------------------------------------------------------
def test_number_forms() -> None:
    assert_ast("1", Number(1.0))
    assert_ast("37.4843", Number(37.4843))
    assert_ast(".001", Number(0.001))  # без ведущего нуля
    assert_ast("2.", Number(2.0))  # без дробной части после точки


def test_inputs_are_case_insensitive_and_lowercased() -> None:
    assert_ast("Close", Input("close"))
    assert_ast("VWAP", Input("vwap"))


def test_adv_is_one_token_with_window() -> None:
    assert_ast("adv30", AdvInput(30))
    assert_ast("ADV20", AdvInput(20))


def test_indclass_levels() -> None:
    assert_ast("IndClass.sector", IndClassRef("sector"))
    assert_ast("indclass.SubIndustry", IndClassRef("subindustry"))


# --- приоритеты и ассоциативность -------------------------------------------
def test_mul_binds_tighter_than_add() -> None:
    assert_ast("1 + 2 * 3", BinaryOp("+", Number(1.0), BinaryOp("*", Number(2.0), Number(3.0))))


def test_power_is_right_assoc_and_binds_tighter_than_mul() -> None:
    assert_ast("2 ^ 3 ^ 2", BinaryOp("^", Number(2.0), BinaryOp("^", Number(3.0), Number(2.0))))
    assert_ast("2 * 3 ^ 2", BinaryOp("*", Number(2.0), BinaryOp("^", Number(3.0), Number(2.0))))


def test_unary_minus() -> None:
    assert_ast("-close", UnaryOp("-", Input("close")))
    assert_ast("-1 * 1", BinaryOp("*", UnaryOp("-", Number(1.0)), Number(1.0)))


def test_parentheses_override_precedence() -> None:
    assert_ast("(1 + 2) * 3", BinaryOp("*", BinaryOp("+", Number(1.0), Number(2.0)), Number(3.0)))


# --- составные формы --------------------------------------------------------
def test_comparison_and_logical() -> None:
    assert_ast("close < open", Comparison("<", Input("close"), Input("open")))
    assert_ast("close || open", Logical("||", Input("close"), Input("open")))


def test_ternary() -> None:
    assert_ast("a ? b : c", Ternary(Input("a"), Input("b"), Input("c")))


def test_call_is_variadic_and_name_case_insensitive() -> None:
    assert_ast(
        "Ts_Rank(close, 5)",
        Call("ts_rank", (Input("close"), Number(5.0))),
    )
    assert_ast(
        "correlation(open, volume, 10)",
        Call("correlation", (Input("open"), Input("volume"), Number(10.0))),
    )


def test_positions_are_recorded() -> None:
    node = parse("close")
    assert node.pos is not None
    assert node.pos.line == 1


# --- синтаксические ошибки --------------------------------------------------
@pytest.mark.parametrize(
    "bad",
    [
        "rank(close) 0.5",  # соседние выражения без оператора
        "1 +",  # неполное выражение
        "(1 + 2",  # несбалансированные скобки
        "close < open < high",  # цепочка сравнений запрещена
        "close ?",  # неполный тернарный оператор
        "",  # пустая строка
    ],
)
def test_syntax_errors_raise_with_position(bad: str) -> None:
    with pytest.raises(DslParseError) as exc:
        parse(bad)
    assert exc.value.pos is not None
