"""Манифест расширения — декларативное описание библиотеки.

Библиотека задается парой `(manifest, payload)`. Манифест хранится в JSON и
содержит имя библиотеки, ее тип и экспортируемые элементы. Payload содержит код:
текст DSL для псевдонимов или исходный код Python для операторов и источников
данных. Здесь манифест разбирается и проверяется, а затем преобразуется в простые
dataclass-структуры. Базовый слой ``plugins`` не зависит от pydantic, поэтому
некорректная библиотека отклоняется с понятным сообщением еще до регистрации.

Каждый элемент объявляет свою сигнатуру в терминах собственной системы типов DSL.
Благодаря этому существующий механизм проверки типов может проверять вызовы
расширений без отдельной логики: аргументы ``field``/``scalar``/``number`` и
результат ``field``/``same_as_arg0``. Элемент типа *data* не требует сигнатуры:
это лист ``Field<Number>``, а не вызов.

Структура элементов по типам библиотек проверяется валидатором ``from_dict``:

- элемент **alias**: ``{name, doc, params: [[pname, kind], ...], body}``
  (``kind`` ∈ field|scalar)
- элемент **operator**: ``{name, doc, params: [kind, ...], result, entry}``
- элемент **data**: ``{name, doc, entry}``
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from backend.dsl.signatures import (
    FIELD_NUMBER,
    ArgKind,
    DslType,
    ResultRule,
    Signature,
)
from backend.plugins.errors import PluginManifestError
from backend.plugins.tiers import PluginKind

# Токены манифеста -> словарь типов аргументов и результатов DSL.
_ARG_KINDS: dict[str, ArgKind] = {
    "field": ArgKind.FIELD_NUMBER,
    "number": ArgKind.NUMBER_SHAPED,
    "scalar": ArgKind.SCALAR_NUMBER,
}
_RESULTS: dict[str, DslType | ResultRule] = {
    "field": FIELD_NUMBER,
    "same_as_arg0": ResultRule.SAME_SHAPE_AS_ARG0,
}
#: Параметры псевдонима должны иметь конкретный тип, потому что тело проверяется
#: относительно одного выбранного типа. Поэтому полиморфный number доступен только для операторов.
_ALIAS_ARG_KINDS = ("field", "scalar")


@dataclass(frozen=True)
class MemberSpec:
    """Один экспортируемый элемент библиотеки: вызов оператора/псевдонима или лист данных."""

    name: str
    doc: str
    #: Сигнатура вызова для операторов и псевдонимов; ``None`` для листов данных.
    signature: Signature | None
    #: Только для псевдонима: имена параметров в порядке связывания в теле.
    param_names: tuple[str, ...] | None
    #: Только для псевдонима: текст тела на DSL.
    body: str | None
    #: Только для оператора или источника данных: имя функции в Python-коде.
    entry: str | None


@dataclass(frozen=True)
class Manifest:
    """Полная библиотека: идентификатор, тип и экспортируемые элементы."""

    name: str
    kind: PluginKind
    version: str
    description: str
    members: tuple[MemberSpec, ...]

    @staticmethod
    def from_dict(data: Any) -> Manifest:
        """Проверяет словарь манифеста и преобразует его в :class:`Manifest`."""
        if not isinstance(data, dict):
            raise PluginManifestError("manifest must be a JSON object")
        name = _require_identifier(data.get("name"), "name")
        kind = _require_kind(data.get("kind"))
        version = str(data.get("version", "0.1.0"))
        description = str(data.get("description", ""))
        raw_members = data.get("members")
        if not isinstance(raw_members, list) or not raw_members:
            raise PluginManifestError("manifest 'members' must be a non-empty list")
        members = tuple(_member_from_dict(m, kind) for m in raw_members)
        seen: set[str] = set()
        for m in members:
            if m.name in seen:
                raise PluginManifestError(f"duplicate member {m.name!r} in library {name!r}")
            seen.add(m.name)
        return Manifest(
            name=name, kind=kind, version=version, description=description, members=members
        )


def _member_from_dict(data: Any, kind: PluginKind) -> MemberSpec:
    if not isinstance(data, dict):
        raise PluginManifestError("each member must be a JSON object")
    name = _require_identifier(data.get("name"), "member name")
    doc = str(data.get("doc", ""))
    if kind is PluginKind.ALIAS:
        return _alias_member(name, doc, data)
    if kind is PluginKind.OPERATOR:
        return _operator_member(name, doc, data)
    return _data_member(name, doc, data)


def _alias_member(name: str, doc: str, data: dict[str, Any]) -> MemberSpec:
    raw_params = data.get("params", [])
    if not isinstance(raw_params, list):
        raise PluginManifestError(f"alias {name!r}: 'params' must be a list of [name, kind]")
    param_names: list[str] = []
    arg_kinds: list[ArgKind] = []
    for pair in raw_params:
        if not (isinstance(pair, (list, tuple)) and len(pair) == 2):
            raise PluginManifestError(f"alias {name!r}: each param must be [name, kind]")
        pname = _require_identifier(pair[0], f"alias {name!r} param name")
        kind_tok = str(pair[1])
        if kind_tok not in _ALIAS_ARG_KINDS:
            raise PluginManifestError(
                f"alias {name!r}: param {pname!r} kind must be one of {_ALIAS_ARG_KINDS}, "
                f"got {kind_tok!r}"
            )
        param_names.append(pname)
        arg_kinds.append(_ARG_KINDS[kind_tok])
    body = data.get("body")
    if not isinstance(body, str) or not body.strip():
        raise PluginManifestError(f"alias {name!r}: 'body' must be a non-empty DSL string")
    # Тип результата псевдонима выводится из его тела при загрузке (см. aliases.py),
    # а сигнатура завершается там же. Здесь сохраняются аргументы и временный тип результата.
    signature = Signature(required=tuple(arg_kinds), result=FIELD_NUMBER)
    return MemberSpec(name, doc, signature, tuple(param_names), body, entry=None)


def _operator_member(name: str, doc: str, data: dict[str, Any]) -> MemberSpec:
    raw_params = data.get("params", [])
    if not isinstance(raw_params, list) or not raw_params:
        raise PluginManifestError(f"operator {name!r}: 'params' must be a non-empty list of kinds")
    arg_kinds: list[ArgKind] = []
    for tok in raw_params:
        if str(tok) not in _ARG_KINDS:
            raise PluginManifestError(
                f"operator {name!r}: param kind must be one of {tuple(_ARG_KINDS)}, got {tok!r}"
            )
        arg_kinds.append(_ARG_KINDS[str(tok)])
    result_tok = str(data.get("result", "field"))
    if result_tok not in _RESULTS:
        raise PluginManifestError(
            f"operator {name!r}: 'result' must be one of {tuple(_RESULTS)}, got {result_tok!r}"
        )
    entry = _require_identifier(data.get("entry"), f"operator {name!r} entry")
    signature = Signature(required=tuple(arg_kinds), result=_RESULTS[result_tok])
    return MemberSpec(name, doc, signature, param_names=None, body=None, entry=entry)


def _data_member(name: str, doc: str, data: dict[str, Any]) -> MemberSpec:
    entry = _require_identifier(data.get("entry"), f"data source {name!r} entry")
    return MemberSpec(name, doc, signature=None, param_names=None, body=None, entry=entry)


def _require_identifier(value: Any, what: str) -> str:
    if not isinstance(value, str) or not value.isidentifier():
        raise PluginManifestError(f"{what} must be an identifier, got {value!r}")
    return value.lower()


def _require_kind(value: Any) -> PluginKind:
    try:
        return PluginKind(str(value))
    except ValueError:
        raise PluginManifestError(
            f"manifest 'kind' must be one of {[k.value for k in PluginKind]}, got {value!r}"
        ) from None
