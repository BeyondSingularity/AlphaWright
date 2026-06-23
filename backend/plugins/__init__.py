"""Система расширений: пользовательские дополнения к DSL для альфа-факторов.

Библиотека добавляет в язык именованные элементы: псевдонимы, то есть композиции
встроенных средств DSL; операторы, то есть функции Python для работы с массивами;
или источники данных, которые формируют новый входной массив размерности T×N.
Вызовы расширений проверяются тем же механизмом проверки типов, что и встроенные
средства языка: библиотека описывает сигнатуру каждого элемента через собственную
систему типов DSL.

То, какие возможности будут доступны при запуске, определяется единым режимом
набора операторов — :class:`~backend.plugins.tiers.PluginTier`. Для режимов,
в которых выполняется пользовательский код, действует строгое правило безопасности.
"""

from __future__ import annotations

from backend.plugins.errors import (
    PluginError,
    PluginExecutionError,
    PluginManifestError,
)
from backend.plugins.manifest import Manifest
from backend.plugins.registry import (
    LoadedLibrary,
    LoadedMember,
    PluginRegistry,
    load_library,
)
from backend.plugins.tiers import PluginKind, PluginTier, runs_user_code, tier_allows

__all__ = [
    "LoadedLibrary",
    "LoadedMember",
    "Manifest",
    "PluginError",
    "PluginExecutionError",
    "PluginKind",
    "PluginManifestError",
    "PluginRegistry",
    "PluginTier",
    "load_library",
    "runs_user_code",
    "tier_allows",
]
