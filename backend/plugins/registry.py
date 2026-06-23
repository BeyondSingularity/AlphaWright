"""Реестр расширений: общий объект для проверки типов и вычислителя.

Реестр строится отдельно для каждого запроса из библиотек, доступных конкретному
пользователю: его собственных и общих. Фильтрация доступа выполняется выше, на
уровне API. Текущий пользователь сохраняется в реестре, поэтому сокращенная запись
``lib::member`` разрешается относительно его библиотеки.

Реестр выполняет две функции:

- для механизма проверки типов он является :class:`~backend.dsl.scope.Scope` и
  отвечает на вопросы вида: "какова сигнатура ``lib::rsi``?" или "каков тип
  ``feed::sentiment``?". Недоступный или отсутствующий элемент просто не попадает
  в реестр и поэтому воспринимается как неизвестный.
- для вычислителя реестр служит таблицей поиска реализации элемента: тела
  псевдонима для подстановки или исходного кода Python для запуска в песочнице.

Загрузка учитывает текущий уровень расширений и никогда не выполняет пользовательский
код. Тело псевдонима разбирается и проходит проверку типов (``aliases.py``), а код
Python для операторов и источников данных проверяется только статически
(``ast.parse``), чтобы подтвердить наличие точек входа. Такой код выполняется
только в песочнице на этапе вычисления.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass

from backend.dsl.ast_nodes import Qualifier
from backend.dsl.signatures import FIELD_NUMBER, DslType, Signature
from backend.plugins.aliases import AliasImpl, compile_alias
from backend.plugins.errors import PluginManifestError
from backend.plugins.manifest import Manifest
from backend.plugins.tiers import PluginKind, PluginTier, tier_allows


@dataclass(frozen=True)
class OperatorImpl:
    """Оператор Python, выполняемый в песочнице: исходный код и точка входа. Сеть недоступна."""

    source: str
    entry: str
    allow_network: bool = False


@dataclass(frozen=True)
class DataImpl:
    """Источник данных Python в песочнице: функция entry для каждого тикера. Сеть доступна."""

    source: str
    entry: str
    allow_network: bool = True


@dataclass(frozen=True)
class LoadedMember:
    """Зарегистрированный элемент: тип расширения, типовой интерфейс и реализация."""

    kind: PluginKind
    #: Сигнатура вызова для псевдонимов и операторов; ``None`` для листов данных.
    signature: Signature | None
    #: Тип листа для элементов данных (``Field<Number>``); ``None`` в остальных случаях.
    leaf_type: DslType | None
    impl: AliasImpl | OperatorImpl | DataImpl


@dataclass(frozen=True)
class LoadedLibrary:
    """Проверенная библиотека: владелец, имя, тип и элементы по именам."""

    owner: str
    name: str
    kind: PluginKind
    members: dict[str, LoadedMember]


def load_library(owner: str, manifest: Manifest, payload: str, tier: PluginTier) -> LoadedLibrary:
    """Проверяет сохраненную библиотеку и преобразует ее в :class:`LoadedLibrary`.

    Отклоняет библиотеку, тип которой не разрешен текущим ``tier``. Компилирует
    тела псевдонимов и статически проверяет, что код операторов и источников данных
    содержит объявленные точки входа. Пользовательский код здесь не выполняется.
    """
    if not tier_allows(tier, manifest.kind):
        raise PluginManifestError(
            f"library {owner}::{manifest.name!r} is a {manifest.kind.value} plugin, "
            f"not permitted at tier {tier.value!r}"
        )
    if manifest.kind is PluginKind.ALIAS:
        members = {m.name: _load_alias(m) for m in manifest.members}
    else:
        entries = _payload_functions(owner, manifest.name, payload)
        members = {
            m.name: _load_python(manifest.kind, m, payload, entries) for m in manifest.members
        }
    return LoadedLibrary(owner=owner, name=manifest.name, kind=manifest.kind, members=members)


def _load_alias(member: object) -> LoadedMember:
    from backend.plugins.manifest import MemberSpec  # локальный импорт сужает тип

    assert isinstance(member, MemberSpec)
    signature, impl = compile_alias(member)
    return LoadedMember(PluginKind.ALIAS, signature=signature, leaf_type=None, impl=impl)


def _load_python(kind: PluginKind, member: object, payload: str, entries: set[str]) -> LoadedMember:
    from backend.plugins.manifest import MemberSpec

    assert isinstance(member, MemberSpec)
    assert member.entry is not None
    if member.entry not in entries:
        raise PluginManifestError(
            f"member {member.name!r} names entry {member.entry!r}, "
            "but the payload defines no such top-level function"
        )
    if kind is PluginKind.OPERATOR:
        impl: OperatorImpl | DataImpl = OperatorImpl(source=payload, entry=member.entry)
        return LoadedMember(kind, signature=member.signature, leaf_type=None, impl=impl)
    impl = DataImpl(source=payload, entry=member.entry)
    return LoadedMember(kind, signature=None, leaf_type=FIELD_NUMBER, impl=impl)


def _payload_functions(owner: str, name: str, payload: str) -> set[str]:
    """Имена функций верхнего уровня, объявленных в payload; проверяется без выполнения кода."""
    if not payload.strip():
        raise PluginManifestError(f"library {owner}::{name!r} requires a Python payload")
    try:
        module = ast.parse(payload)
    except SyntaxError as exc:
        raise PluginManifestError(f"library {owner}::{name!r} payload: {exc}") from exc
    return {node.name for node in module.body if isinstance(node, ast.FunctionDef)}


class PluginRegistry:
    """Реестр для одного запроса: :class:`Scope` и поиск реализаций элементов."""

    def __init__(self, libraries: list[LoadedLibrary], current_user: str) -> None:
        self._index: dict[tuple[str, str], LoadedLibrary] = {
            (lib.owner, lib.name): lib for lib in libraries
        }
        self._user = current_user

    def _resolve(self, qualifier: Qualifier, member: str) -> LoadedMember | None:
        owner = qualifier.owner if qualifier.owner is not None else self._user
        library = self._index.get((owner, qualifier.lib))
        return None if library is None else library.members.get(member)

    # --- Scope для механизма проверки типов ---------------------------------
    def param(self, name: str) -> DslType | None:
        return None  # при использовании реестра параметров тела псевдонима нет

    def operator(self, qualifier: Qualifier, member: str) -> Signature | None:
        found = self._resolve(qualifier, member)
        if found is None or found.kind is PluginKind.DATA:
            return None
        return found.signature

    def data_input(self, qualifier: Qualifier, member: str) -> DslType | None:
        found = self._resolve(qualifier, member)
        if found is None or found.kind is not PluginKind.DATA:
            return None
        return found.leaf_type

    # --- поиск элементов для вычислителя ------------------------------------
    def member(self, qualifier: Qualifier, member: str) -> LoadedMember | None:
        return self._resolve(qualifier, member)
