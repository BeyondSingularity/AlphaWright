"""
Загрузка библиотек: ограничения по уровню,
проверка точек входа, разрешение в реестре и сокращенная запись.
"""

from __future__ import annotations

import pytest

from backend.dsl.ast_nodes import Qualifier
from backend.plugins.errors import PluginManifestError
from backend.plugins.manifest import Manifest
from backend.plugins.registry import PluginRegistry, load_library
from backend.plugins.tiers import PluginKind, PluginTier

_OP = Manifest.from_dict(
    {
        "name": "ind",
        "kind": "operator",
        "members": [{"name": "twice", "params": ["field"], "result": "field", "entry": "twice"}],
    }
)
_OP_SRC = "def twice(x):\n    return x * 2\n"


def test_operator_rejected_below_its_tier() -> None:
    with pytest.raises(PluginManifestError, match="not permitted at tier"):
        load_library("me", _OP, _OP_SRC, PluginTier.ALIASES)


def test_missing_entry_point_rejected() -> None:
    with pytest.raises(PluginManifestError, match="no such top-level function"):
        load_library("me", _OP, "def other(x):\n    return x\n", PluginTier.OPERATORS)


def test_python_payload_syntax_error_rejected() -> None:
    with pytest.raises(PluginManifestError, match="payload"):
        load_library("me", _OP, "def twice(x):\n    return x *\n", PluginTier.OPERATORS)


def test_shorthand_resolves_to_current_user() -> None:
    lib = load_library("alice", _OP, _OP_SRC, PluginTier.OPERATORS)
    registry = PluginRegistry([lib], current_user="alice")
    # сокращенная запись `ind::twice` -> владелец по умолчанию равен текущему пользователю alice
    assert registry.operator(Qualifier(lib="ind"), "twice") is not None
    # полная квалификация с alice тоже разрешается
    assert registry.operator(Qualifier(lib="ind", owner="alice"), "twice") is not None
    # другой владелец не разрешается
    assert registry.operator(Qualifier(lib="ind", owner="bob"), "twice") is None


def test_cross_user_resolution_requires_owner_in_registry() -> None:
    alice_lib = load_library("alice", _OP, _OP_SRC, PluginTier.OPERATORS)
    registry = PluginRegistry([alice_lib], current_user="bob")
    # bob явно ссылается на общую библиотеку alice -> разрешается
    assert registry.operator(Qualifier(lib="ind", owner="alice"), "twice") is not None
    # сокращенная запись bob указывает на его собственную ind, которая не загружена -> неизвестно
    assert registry.operator(Qualifier(lib="ind"), "twice") is None


def test_kind_separation_in_scope() -> None:
    op_lib = load_library("me", _OP, _OP_SRC, PluginTier.OPERATORS)
    registry = PluginRegistry([op_lib], current_user="me")
    member = registry.member(Qualifier(lib="ind"), "twice")
    assert member is not None and member.kind is PluginKind.OPERATOR
    # оператор не является листом данных, поэтому data_input его не разрешает
    assert registry.data_input(Qualifier(lib="ind"), "twice") is None
