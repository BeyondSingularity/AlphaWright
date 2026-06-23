"""Проверка типов и формы выражений: стадия 4 конвейера.

Обходит AST снизу вверх, выводит :class:`DslType` для каждого узла и проверяет
каждую операцию по её правилу. Так целый класс ошибок формы, характерный для
предыдущей реализации, отклоняется *до* обращения к данным. При первом
несоответствии вызывается :class:`DslTypeError` с позицией проблемного узла
в исходном тексте.

В алгебре типов есть одна связь подтипирования: ``Boolean <: Number``.
Сравнение даёт число 0/1, что соответствует отношению ``bool ⊂ int`` в Python.
Расширение типа выполняется неявно: ``(x < y) * -1`` проходит проверку.
Сужение типа не выполняется: обычное число не принимается как условие
тернарного оператора.
"""

from __future__ import annotations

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
    Qualifier,
    Ternary,
    UnaryOp,
)
from backend.dsl.errors import DslTypeError
from backend.dsl.scope import EMPTY_SCOPE, Scope
from backend.dsl.signatures import (
    FIELD_NUMBER,
    INPUTS,
    OPERATORS,
    SCALAR_INDCLASS,
    SCALAR_NUMBER,
    DslType,
    Element,
    Shape,
    Signature,
    element_assignable,
)


def check(node: Expr, scope: Scope = EMPTY_SCOPE) -> DslType:
    """Выводит и проверяет тип ``node`` либо вызывает :class:`DslTypeError`.

    ``scope`` предоставляет всё, что находится за пределами встроенных элементов:
    plugin-операторы, plugin-источники данных и параметры тела псевдонима. По
    умолчанию используются только встроенные элементы.
    """
    match node:
        case Number():
            return SCALAR_NUMBER
        case Input(name=name, namespace=ns):
            return _check_input(node, name, ns, scope)
        case AdvInput():
            return FIELD_NUMBER
        case IndClassRef():
            return SCALAR_INDCLASS
        case UnaryOp(op=op, operand=operand):
            t = check(operand, scope)
            _require_number(t, operand, f"unary {op!r}")
            return DslType(t.shape, Element.NUMBER)
        case BinaryOp(op=op, left=left, right=right):
            lt, rt = check(left, scope), check(right, scope)
            _require_number(lt, left, f"operator {op!r}")
            _require_number(rt, right, f"operator {op!r}")
            return DslType(_broadcast(lt, rt), Element.NUMBER)
        case Comparison(op=op, left=left, right=right):
            lt, rt = check(left, scope), check(right, scope)
            _require_number(lt, left, f"comparison {op!r}")
            _require_number(rt, right, f"comparison {op!r}")
            return DslType(_broadcast(lt, rt), Element.BOOLEAN)
        case Logical(op=op, left=left, right=right):
            lt, rt = check(left, scope), check(right, scope)
            _require_boolean(lt, left, f"logical {op!r}")
            _require_boolean(rt, right, f"logical {op!r}")
            return DslType(_broadcast(lt, rt), Element.BOOLEAN)
        case Ternary(cond=cond, if_true=if_true, if_false=if_false):
            ct, tt, ft = check(cond, scope), check(if_true, scope), check(if_false, scope)
            _require_boolean(ct, cond, "ternary condition")
            _require_number(tt, if_true, "ternary branch")
            _require_number(ft, if_false, "ternary branch")
            return DslType(_broadcast(ct, tt, ft), Element.NUMBER)
        case Call(name=name, args=args, namespace=ns):
            return _check_call(node, name, args, ns, scope)


def _check_input(node: Input, name: str, ns: Qualifier | None, scope: Scope) -> DslType:
    if ns is None:
        # Параметр тела псевдонима перекрывает встроенные входы; иначе это встроенный вход.
        pt = scope.param(name)
        if pt is not None:
            return pt
        t = INPUTS.get(name)
        if t is None:
            raise DslTypeError(f"unknown input {name!r}", node.pos)
        return t
    t = scope.data_input(ns, name)
    if t is None:
        raise DslTypeError(f"unknown input {ns}::{name}", node.pos)
    return t


def _check_call(
    node: Call, name: str, args: tuple[Expr, ...], ns: Qualifier | None, scope: Scope
) -> DslType:
    sig = _resolve_operator(node, name, ns, scope)
    lo, hi = len(sig.required), len(sig.required) + len(sig.optional)
    if not lo <= len(args) <= hi:
        label = name if ns is None else f"{ns}::{name}"
        raise DslTypeError(
            f"operator {label!r} takes {sig.arity_label()} argument(s), got {len(args)}",
            node.pos,
        )
    arg_types: list[DslType] = []
    for i, arg in enumerate(args):
        kind = sig.required[i] if i < lo else sig.optional[i - lo]
        at = check(arg, scope)
        if not kind.accepts(at):
            label = name if ns is None else f"{ns}::{name}"
            raise DslTypeError(
                f"argument {i + 1} of {label!r} must be {kind.value}, got {at}", arg.pos
            )
        arg_types.append(at)
    if isinstance(sig.result, DslType):
        return sig.result
    return DslType(arg_types[0].shape, Element.NUMBER)


def _resolve_operator(node: Call, name: str, ns: Qualifier | None, scope: Scope) -> Signature:
    """Находит сигнатуру вызова: встроенный оператор при ``ns is None`` или элемент plugin."""
    if ns is None:
        sig = OPERATORS.get(name)
        if sig is None:
            raise DslTypeError(f"unknown operator {name!r}", node.pos)
        return sig
    sig = scope.operator(ns, name)
    if sig is None:
        raise DslTypeError(f"unknown operator {ns}::{name}", node.pos)
    return sig


def _broadcast(*types: DslType) -> Shape:
    """Форма результата поэлементной операции: Field, если хотя бы один операнд имеет форму Field"""
    return Shape.FIELD if any(t.shape is Shape.FIELD for t in types) else Shape.SCALAR


def _require_number(t: DslType, node: Expr, ctx: str) -> None:
    # Boolean здесь принимается за счёт расширения типа: Boolean <: Number.
    if not element_assignable(t.element, Element.NUMBER):
        raise DslTypeError(f"{ctx} expects a Number, got {t}", node.pos)


def _require_boolean(t: DslType, node: Expr, ctx: str) -> None:
    # Строгая проверка: сужения из Number нет, поэтому не-bool условия отклоняются.
    if t.element is not Element.BOOLEAN:
        raise DslTypeError(f"{ctx} expects a Boolean, got {t}", node.pos)
