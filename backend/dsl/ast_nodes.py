"""Абстрактное синтаксическое дерево для DSL альфа-формул.

Эти узлы являются *результатом* фазы 2: это простые данные без собственного
поведения, описывающие смысл формулы после удаления синтаксического шума —
скобок, пробелов и подобных деталей. По одному и тому же дереву проходит
проверка типов в этом модуле, вычислитель в фазе 3 и объяснитель на естественном
языке в фазе 7. Именно поэтому узлы не содержат собственной логики.

Каждый узел может хранить :class:`SourcePos`, чтобы ошибка типов могла указать
на конкретное место в исходном тексте.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SourcePos:
    """Позиция в исходном тексте с нумерацией от 1, как её сообщает Lark."""

    line: int
    column: int

    def __str__(self) -> str:
        return f"line {self.line}, col {self.column}"


@dataclass(frozen=True)
class Qualifier:
    """Пространство имён plugin-ссылки: ``owner::lib`` или сокращённая форма ``lib``.

    ``owner is None`` соответствует сокращению ``lib::member`` — «моя библиотека».
    Во время проверки :class:`~backend.dsl.scope.Scope` разрешает его как библиотеку
    текущего пользователя. Полная форма ``owner::lib::member`` содержит и владельца,
    и библиотеку. Завершающий ``member`` не входит в qualifier: он хранится в поле
    ``name`` у соответствующего узла.
    """

    lib: str
    owner: str | None = None

    def __str__(self) -> str:
        return f"{self.owner}::{self.lib}" if self.owner is not None else self.lib


@dataclass(frozen=True)
class Number:
    """Числовой литерал, например ``1``, ``37.4843``, ``.001``, ``2.``."""

    value: float
    pos: SourcePos | None = None


@dataclass(frozen=True)
class Input:
    """Именованный вход рыночных данных, например ``close``, ``vwap``, ``cap``, ``returns``.

    ``name`` приводится к нижнему регистру, поскольку язык не чувствителен к регистру.
    Лист plugin-источника данных содержит ``namespace`` вида
    ``owner::lib::sentiment``; у встроенных входов это поле равно ``None``.
    """

    name: str
    pos: SourcePos | None = None
    namespace: Qualifier | None = None


@dataclass(frozen=True)
class AdvInput:
    """Параметризованный вход среднего дневного объёма, например ``adv30`` → ``window=30``."""

    window: int
    pos: SourcePos | None = None


@dataclass(frozen=True)
class IndClassRef:
    """Селектор отраслевой классификации, например ``IndClass.sector``.

    ``level`` — приведённая к нижнему регистру детализация:
    ``sector`` / ``industry`` / ``subindustry``. Такой узел допустим только как
    группирующий аргумент ``indneutralize``.
    """

    level: str
    pos: SourcePos | None = None


@dataclass(frozen=True)
class UnaryOp:
    """Унарный ``+`` или ``-``, применённый к операнду."""

    op: str
    operand: Expr
    pos: SourcePos | None = None


@dataclass(frozen=True)
class BinaryOp:
    """Бинарная арифметическая операция: ``+ - * / ^``."""

    op: str
    left: Expr
    right: Expr
    pos: SourcePos | None = None


@dataclass(frozen=True)
class Comparison:
    """Сравнение: ``< > <= >= == !=``. Возвращает булево значение."""

    op: str
    left: Expr
    right: Expr
    pos: SourcePos | None = None


@dataclass(frozen=True)
class Logical:
    """Логическая связка для булевых значений: ``||`` / ``&&``."""

    op: str
    left: Expr
    right: Expr
    pos: SourcePos | None = None


@dataclass(frozen=True)
class Ternary:
    """Условное выражение ``cond ? if_true : if_false``."""

    cond: Expr
    if_true: Expr
    if_false: Expr
    pos: SourcePos | None = None


@dataclass(frozen=True)
class Call:
    """Вызов оператора или функции, например ``rank(x)`` или ``correlation(x, y, 5)``.

    ``name`` приводится к нижнему регистру, поскольку имена операторов не чувствительны
    к регистру. Вызов plugin-оператора или псевдонима содержит ``namespace``
    (``lib::rsi``, ``owner::lib::rsi``); у встроенных операторов это поле равно
    ``None``.
    """

    name: str
    args: tuple[Expr, ...]
    pos: SourcePos | None = None
    namespace: Qualifier | None = None


#: Любой узел выражения -- объединение, которое создаёт парсер и использует проверка типов.
Expr = (
    Number
    | Input
    | AdvInput
    | IndClassRef
    | UnaryOp
    | BinaryOp
    | Comparison
    | Logical
    | Ternary
    | Call
)
