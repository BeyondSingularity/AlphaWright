"""Разбор ссылок на элементы расширений с пространством имен (``owner::lib::member``)."""

from __future__ import annotations

import pytest

from backend.dsl import parse
from backend.dsl.ast_nodes import Call, Input, Qualifier
from backend.dsl.errors import DslParseError


def test_two_segment_call_is_own_library() -> None:
    node = parse("indicators::ema(close, 12)")
    assert isinstance(node, Call)
    assert node.name == "ema"
    assert node.namespace == Qualifier(lib="indicators", owner=None)


def test_three_segment_call_carries_owner() -> None:
    node = parse("alice::indicators::ema(close, 12)")
    assert isinstance(node, Call)
    assert node.name == "ema"
    assert node.namespace == Qualifier(lib="indicators", owner="alice")


def test_qualified_input_leaf() -> None:
    node = parse("alice::feed::sentiment")
    assert isinstance(node, Input)
    assert node.name == "sentiment"
    assert node.namespace == Qualifier(lib="feed", owner="alice")


def test_qualified_names_are_lower_cased() -> None:
    node = parse("Alice::Indicators::EMA(close, 5)")
    assert isinstance(node, Call)
    assert node.name == "ema"
    assert node.namespace == Qualifier(lib="indicators", owner="alice")


def test_four_segments_is_a_parse_error() -> None:
    with pytest.raises(DslParseError, match="at most owner::lib::member"):
        parse("a::b::c::d")


def test_four_segment_call_is_a_parse_error() -> None:
    with pytest.raises(DslParseError):
        parse("a::b::c::d(close)")


def test_bare_names_are_not_namespaced() -> None:
    node = parse("rank(close)")
    assert isinstance(node, Call)
    assert node.namespace is None
