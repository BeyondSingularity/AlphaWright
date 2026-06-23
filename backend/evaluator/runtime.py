"""Рекурсивное вычисление: типизированное AST + контекст данных → значение.

``evaluate`` выполняет обход дерева в обратном порядке: его ``match`` повторяет
структуру проверки типов из ``backend/dsl/types.py``. Там проверка возвращала
*тип*, а здесь возвращается *значение*: скаляр или Field размера T×N. К моменту
вычисления AST уже прошло проверку типов, поэтому дополнительная валидация здесь
не выполняется; формы согласованы заранее, а остальное делает broadcasting NumPy.

Синтаксические операторы (``+ - * / ^``, унарные ``±``, сравнения, ``|| &&`` и
тернарный оператор) представлены отдельными видами узлов AST и обрабатываются
на месте. Именованные операторы приходят как узлы ``Call``: встроенные операторы
вызываются через ``operators.TABLE``. Единственное исключение — ``indneutralize``:
его второй аргумент является селектором группировки, а не значением.

Plugins — второй путь диспетчеризации, который используется, если у узла задан
``namespace``:

- plugin-псевдоним раскрывается на месте: его аргументы вычисляются,
  связываются с параметрами псевдонима, после чего обходится тело псевдонима;
  это чистый DSL, без выполнения нового кода;
- plugin-оператор получает вычисленные значения аргументов и выполняется
  в отдельном sandbox-процессе;
- plugin-источник данных разрешается через контекст вычисления, также с
  использованием sandbox.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import cast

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
from backend.evaluator import operators
from backend.evaluator.context import EvalContext
from backend.evaluator.operators import Value
from backend.plugins import sandbox
from backend.plugins.aliases import AliasImpl
from backend.plugins.registry import OperatorImpl
from backend.types import Field

Params = Mapping[str, Value]
_NO_PARAMS: Params = {}


def evaluate(node: Expr, ctx: EvalContext, params: Params = _NO_PARAMS) -> Value:
    """Вычисляет один узел AST в контексте ``ctx`` и возвращает скаляр или Field.

    ``params`` хранит привязки параметров псевдонима во время обхода его тела.
    Для обычной формулы он пуст, а простые имена разрешаются как входы рыночных данных.
    """
    match node:
        case Number(value=value):
            return value
        case Input(name=name, namespace=ns):
            if ns is None:
                return params[name] if name in params else ctx.input(name)
            return ctx.plugin_input(ns, name)
        case AdvInput(window=window):
            return ctx.adv(window)
        case UnaryOp(op=op, operand=operand):
            return operators.unary(op, evaluate(operand, ctx, params))
        case BinaryOp(op=op, left=left, right=right):
            return operators.binary(op, evaluate(left, ctx, params), evaluate(right, ctx, params))
        case Comparison(op=op, left=left, right=right):
            return operators.compare(op, evaluate(left, ctx, params), evaluate(right, ctx, params))
        case Logical(op=op, left=left, right=right):
            return operators.logical(op, evaluate(left, ctx, params), evaluate(right, ctx, params))
        case Ternary(cond=cond, if_true=if_true, if_false=if_false):
            return operators.ternary(
                evaluate(cond, ctx, params),
                evaluate(if_true, ctx, params),
                evaluate(if_false, ctx, params),
            )
        case Call(name=name, args=args, namespace=ns):
            if ns is None:
                return _call(name, args, ctx, params)
            return _plugin_call(ns, name, args, ctx, params)
        case IndClassRef():
            raise RuntimeError("IndClass selector evaluated outside indneutralize")


def _call(name: str, args: tuple[Expr, ...], ctx: EvalContext, params: Params) -> Value:
    if name == "indneutralize":
        field = cast(Field, evaluate(args[0], ctx, params))  # FIELD_NUMBER, согласно проверке типов
        selector = args[1]
        assert isinstance(selector, IndClassRef)  # гарантировано проверкой типов
        return operators.indneutralize(field, ctx.groups(selector.level))
    values = [evaluate(arg, ctx, params) for arg in args]
    return operators.TABLE[name](*values)


def _plugin_call(
    ns: Qualifier, name: str, args: tuple[Expr, ...], ctx: EvalContext, params: Params
) -> Value:
    assert ctx.registry is not None
    member = ctx.registry.member(ns, name)
    assert member is not None
    if isinstance(member.impl, AliasImpl):
        arg_values = [evaluate(arg, ctx, params) for arg in args]
        bound = dict(zip(member.impl.param_names, arg_values, strict=True))
        return evaluate(member.impl.body, ctx, bound)
    assert isinstance(member.impl, OperatorImpl)
    arg_values = [evaluate(arg, ctx, params) for arg in args]
    return sandbox.run_operator(
        member.impl.source,
        member.impl.entry,
        arg_values,
        allow_network=member.impl.allow_network,
    )
