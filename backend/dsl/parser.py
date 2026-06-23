"""Разбор текста формулы в AST.

Два шага, соответствующие стадиям 2–3 конвейера: движок Earley из Lark
преобразует текст в дерево разбора по грамматике, затем :class:`_ToAst`
сводит его к чистым узлам без собственного поведения из ``ast_nodes``.
Синтаксические ошибки возвращаются как :class:`DslParseError` с позицией
в исходном тексте.
"""

from __future__ import annotations

from pathlib import Path

from lark import Lark, Token, Transformer, v_args
from lark.exceptions import UnexpectedInput, VisitError
from lark.tree import Meta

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
    SourcePos,
    Ternary,
    UnaryOp,
)
from backend.dsl.errors import DslError, DslParseError

_GRAMMAR = Path(__file__).with_name("grammar.lark").read_text(encoding="utf-8")


def _pos(meta: Meta) -> SourcePos | None:
    return None if meta.empty else SourcePos(meta.line, meta.column)


@v_args(meta=True)
class _ToAst(Transformer[Token, Expr]):
    """Преобразует дерево разбора Lark в узлы AST проекта: по одному методу на alias грамматики."""

    def start(self, meta: Meta, children: list[Expr]) -> Expr:
        return children[0]

    def number(self, meta: Meta, children: list[object]) -> Expr:
        return Number(float(str(children[0])), _pos(meta))

    def input(self, meta: Meta, children: list[object]) -> Expr:
        return Input(str(children[0]).lower(), _pos(meta))

    def adv(self, meta: Meta, children: list[object]) -> Expr:
        return AdvInput(int(str(children[0])[3:]), _pos(meta))

    def indclass(self, meta: Meta, children: list[object]) -> Expr:
        level = str(children[0]).split(".", 1)[1].lower()
        return IndClassRef(level, _pos(meta))

    def unaryop(self, meta: Meta, children: list[object]) -> Expr:
        op, operand = children
        assert isinstance(operand, Expr)
        return UnaryOp(str(op), operand, _pos(meta))

    def binop(self, meta: Meta, children: list[object]) -> Expr:
        left, op, right = children
        assert isinstance(left, Expr) and isinstance(right, Expr)
        return BinaryOp(str(op), left, right, _pos(meta))

    def compare(self, meta: Meta, children: list[object]) -> Expr:
        left, op, right = children
        assert isinstance(left, Expr) and isinstance(right, Expr)
        return Comparison(str(op), left, right, _pos(meta))

    def logical(self, meta: Meta, children: list[object]) -> Expr:
        left, op, right = children
        assert isinstance(left, Expr) and isinstance(right, Expr)
        return Logical(str(op), left, right, _pos(meta))

    def ternary(self, meta: Meta, children: list[Expr]) -> Expr:
        cond, if_true, if_false = children
        return Ternary(cond, if_true, if_false, _pos(meta))

    def arglist(self, meta: Meta, children: list[Expr]) -> tuple[Expr, ...]:
        return tuple(children)

    def funccall(self, meta: Meta, children: list[object]) -> Expr:
        name, args = children
        assert isinstance(args, tuple)
        return Call(str(name).lower(), args, _pos(meta))

    def qualcall(self, meta: Meta, children: list[object]) -> Expr:
        qualname, args = children
        assert isinstance(args, tuple)
        qual, member = _split_qualname(qualname, _pos(meta))
        return Call(member, args, _pos(meta), namespace=qual)

    def qualinput(self, meta: Meta, children: list[object]) -> Expr:
        qual, member = _split_qualname(children[0], _pos(meta))
        return Input(member, _pos(meta), namespace=qual)


def _split_qualname(token: object, pos: SourcePos | None) -> tuple[Qualifier, str]:
    """Преобразует токен ``owner::lib::member`` / ``lib::member`` в пару
    (qualifier, member).

    Последний сегмент считается member, остальные образуют пространство имён.
    Допустимы только два или три сегмента. Большее число сегментов лексически
    может быть разобрано, но не имеет смысла как квалифицированное имя, поэтому
    здесь отклоняется с указанием позиции.
    """
    *prefix, member = str(token).lower().split("::")
    if len(prefix) == 1:
        return Qualifier(lib=prefix[0]), member
    if len(prefix) == 2:
        return Qualifier(lib=prefix[1], owner=prefix[0]), member
    raise DslParseError("a qualified name has at most owner::lib::member (three segments)", pos)


_PARSER = Lark(_GRAMMAR, parser="earley", propagate_positions=True)
_TRANSFORMER = _ToAst()


def parse(text: str) -> Expr:
    """Разбирает текст формулы в AST с проверенной формой или вызывает :class:`DslParseError`."""
    try:
        tree = _PARSER.parse(text)
    except UnexpectedInput as exc:
        pos = SourcePos(exc.line, exc.column)
        raise DslParseError("could not parse formula", pos) from exc
    try:
        return _TRANSFORMER.transform(tree)
    except VisitError as exc:
        if isinstance(exc.orig_exc, DslError):
            raise exc.orig_exc from None
        raise
