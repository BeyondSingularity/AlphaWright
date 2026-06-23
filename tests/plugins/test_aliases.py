"""Компиляция псевдонимов: разбор и проверка типов тела, запрет межбиблиотечных ссылок."""

from __future__ import annotations

import pytest

from backend.dsl.signatures import FIELD_NUMBER
from backend.plugins.errors import PluginManifestError
from backend.plugins.manifest import Manifest
from backend.plugins.registry import load_library
from backend.plugins.tiers import PluginTier


def _alias_lib(body: str, params: list[list[str]] | None = None) -> Manifest:
    return Manifest.from_dict(
        {
            "name": "lib",
            "kind": "alias",
            "members": [
                {"name": "f", "params": params or [["x", "field"], ["d", "scalar"]], "body": body}
            ],
        }
    )


def test_zscore_compiles_and_infers_field_result() -> None:
    lib = load_library(
        "me", _alias_lib("(x - sum(x, d) / d) / stddev(x, d)"), "", PluginTier.ALIASES
    )
    member = lib.members["f"]
    assert member.signature is not None and member.signature.result == FIELD_NUMBER


def test_cross_library_reference_is_rejected() -> None:
    with pytest.raises(PluginManifestError, match="built-in"):
        load_library("me", _alias_lib("other::g(x) + d"), "", PluginTier.ALIASES)


def test_body_type_error_is_rejected() -> None:
    # x имеет тип Field<Number>, а не Boolean, поэтому не может быть условием тернарного оператора.
    with pytest.raises(PluginManifestError):
        load_library("me", _alias_lib("x ? x : x"), "", PluginTier.ALIASES)


def test_unknown_input_in_body_is_rejected() -> None:
    with pytest.raises(PluginManifestError):
        load_library("me", _alias_lib("foobar + x"), "", PluginTier.ALIASES)


def test_parameters_shadow_builtins() -> None:
    # Здесь `close` — параметр, а не рыночный вход, поэтому псевдоним с одним параметром работает.
    lib = load_library(
        "me", _alias_lib("rank(close)", params=[["close", "field"]]), "", PluginTier.ALIASES
    )
    assert "f" in lib.members
