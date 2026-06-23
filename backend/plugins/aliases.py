"""Псевдонимы — безопасный по построению уровень расширений.

Псевдоним — это именованная композиция DSL, например:
``zscore(x, d) := (x - sum(x, d) / d) / stddev(x, d)``.
Он не выполняет новый код: при загрузке тело псевдонима разбирается в обычное
типизированное AST и проходит проверку типов. При вычислении это тело обрабатывается
собственным вычислителем, а аргументы вызова связываются с параметрами
(``runtime.py``). Поэтому уровень ``aliases`` подходит для публичного экземпляра
системы.

Безопасность и завершаемость обеспечиваются двумя правилами:

- Тело псевдонима может ссылаться только на встроенные операторы, входные данные
  и собственные параметры. Оно не может ссылаться на другую библиотеку. Поскольку
  связей вида псевдоним → псевдоним нет, рекурсия и циклы невозможны: завершение
  следует из структуры выражения, а не проверяется динамически.
- Тип результата псевдонима выводится из его тела после проверки типов и сохраняется
  в сигнатуре, поэтому вызовы псевдонима проверяются так же, как вызовы встроенных
  средств.
"""

from __future__ import annotations

from dataclasses import dataclass

from backend.dsl import DslError, parse
from backend.dsl.ast_nodes import (
    BinaryOp,
    Call,
    Comparison,
    Expr,
    Input,
    Logical,
    Ternary,
    UnaryOp,
)
from backend.dsl.scope import Scope
from backend.dsl.signatures import (
    FIELD_NUMBER,
    SCALAR_NUMBER,
    ArgKind,
    DslType,
    Signature,
)
from backend.dsl.types import check
from backend.plugins.errors import PluginManifestError
from backend.plugins.manifest import MemberSpec

#: Вид аргумента параметра псевдонима однозначно задает его конкретный тип.
_PARAM_TYPE: dict[ArgKind, DslType] = {
    ArgKind.FIELD_NUMBER: FIELD_NUMBER,
    ArgKind.SCALAR_NUMBER: SCALAR_NUMBER,
}


@dataclass(frozen=True)
class AliasImpl:
    """Скомпилированный псевдоним: имена параметров и AST тела после проверки типов."""

    param_names: tuple[str, ...]
    body: Expr


class _AliasBodyScope:
    """Разрешает параметры тела псевдонима и запрещает межбиблиотечные ссылки."""

    def __init__(self, params: dict[str, DslType]) -> None:
        self._params = params

    def param(self, name: str) -> DslType | None:
        return self._params.get(name)

    def operator(self, qualifier: object, member: str) -> Signature | None:
        return None

    def data_input(self, qualifier: object, member: str) -> DslType | None:
        return None


def compile_alias(member: MemberSpec) -> tuple[Signature, AliasImpl]:
    """Проверяет элемент-псевдоним и возвращает его итоговую сигнатуру и реализацию.

    Выбрасывает :class:`PluginManifestError`, если тело не разбирается, ссылается
    на другую библиотеку или не проходит проверку типов при объявленных типах параметров.
    """
    assert member.body is not None and member.param_names is not None  # инварианты псевдонима
    assert member.signature is not None
    try:
        body = parse(member.body)
    except DslError as exc:
        raise PluginManifestError(f"alias {member.name!r} body: {exc}") from exc

    qualified = _first_qualified(body)
    if qualified is not None:
        raise PluginManifestError(
            f"alias {member.name!r} body may use only built-in operators and its "
            f"parameters, but references {qualified!r}"
        )

    params = {
        pname: _PARAM_TYPE[kind]
        for pname, kind in zip(member.param_names, member.signature.required, strict=True)
    }
    scope: Scope = _AliasBodyScope(params)
    try:
        result = check(body, scope)
    except DslError as exc:
        raise PluginManifestError(f"alias {member.name!r} body: {exc}") from exc

    signature = Signature(required=member.signature.required, result=result)
    return signature, AliasImpl(param_names=member.param_names, body=body)


def _first_qualified(node: Expr) -> str | None:
    """Текст первой найденной ссылки с пространством имен или None."""
    match node:
        case Input(namespace=ns) if ns is not None:
            return f"{ns}::{node.name}"
        case Call(namespace=ns) if ns is not None:
            return f"{ns}::{node.name}"
        case Call(args=args):
            return _first_in(args)
        case UnaryOp(operand=operand):
            return _first_qualified(operand)
        case (
            BinaryOp(left=left, right=right)
            | Comparison(left=left, right=right)
            | Logical(left=left, right=right)
        ):
            return _first_qualified(left) or _first_qualified(right)
        case Ternary(cond=cond, if_true=if_true, if_false=if_false):
            return _first_in((cond, if_true, if_false))
        case _:
            return None


def _first_in(nodes: tuple[Expr, ...]) -> str | None:
    for n in nodes:
        found = _first_qualified(n)
        if found is not None:
            return found
    return None
