"""Иерархия уровней расширений: какие типы разрешены и какие уровни выполняют код."""

from __future__ import annotations

from backend.plugins.tiers import PluginKind, PluginTier, runs_user_code, tier_allows


def test_tiers_nest() -> None:
    assert tier_allows(PluginTier.ALIASES, PluginKind.ALIAS)
    assert not tier_allows(PluginTier.ALIASES, PluginKind.OPERATOR)
    assert not tier_allows(PluginTier.ALIASES, PluginKind.DATA)

    assert tier_allows(PluginTier.OPERATORS, PluginKind.ALIAS)
    assert tier_allows(PluginTier.OPERATORS, PluginKind.OPERATOR)
    assert not tier_allows(PluginTier.OPERATORS, PluginKind.DATA)

    assert all(tier_allows(PluginTier.DATA, kind) for kind in PluginKind)
    assert not any(tier_allows(PluginTier.OFF, kind) for kind in PluginKind)


def test_only_operator_and_data_run_user_code() -> None:
    assert not runs_user_code(PluginTier.OFF)
    assert not runs_user_code(PluginTier.ALIASES)
    assert runs_user_code(PluginTier.OPERATORS)
    assert runs_user_code(PluginTier.DATA)
