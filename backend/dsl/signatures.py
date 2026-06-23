"""Словарь типов DSL и таблицы сигнатур встроенных операторов.

Этот модуль содержит *данные*, к которым обращается проверка типов; сам
*алгоритм* обхода AST находится в ``types.py``. Такое разделение также позволяет
plugin-системе фазы 6 расширять язык, добавляя сюда новые записи без изменения
проверки типов.

Модель типов имеет две независимые оси

- **shape** ∈ {``Scalar``, ``Field``} — одиночное значение или полная матрица T×N.
- **element** ∈ {``Number``, ``Boolean``, ``IndClass``} — содержимое каждой ячейки.

Формы ``Series`` / ``Universe`` намеренно отсутствуют: ни одно подвыражение
в корпусе не имеет такой формы. Различие между временным рядом и
межинструментальным срезом является свойством того, что *делает* оператор,
а не свойством значения, передаваемого между операторами.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Shape(Enum):
    SCALAR = "Scalar"
    FIELD = "Field"


class Element(Enum):
    NUMBER = "Number"
    BOOLEAN = "Boolean"
    INDCLASS = "IndClass"


def element_assignable(actual: Element, expected: Element) -> bool:
    """Подтипирование видов элементов: ``Boolean <: Number``; булево значение является числом 0/1.

    Значение вида ``actual`` можно использовать там, где ожидается ``expected``,
    если виды совпадают или ``actual`` является подтипом ``expected``. Единственная
    связь подтипирования — Boolean -> Number, то есть расширение типа. Обратного
    перехода Number -> Boolean нет, поскольку это было бы сужением; позиции, где
    ожидается boolean, остаются строгими.
    """
    return actual is expected or (expected is Element.NUMBER and actual is Element.BOOLEAN)


@dataclass(frozen=True)
class DslType:
    """Тип значения: форма вместе с видом элемента."""

    shape: Shape
    element: Element

    def __str__(self) -> str:
        return f"{self.shape.value}<{self.element.value}>"


# Удобные константы для часто используемых типов.
FIELD_NUMBER = DslType(Shape.FIELD, Element.NUMBER)
SCALAR_NUMBER = DslType(Shape.SCALAR, Element.NUMBER)
FIELD_BOOLEAN = DslType(Shape.FIELD, Element.BOOLEAN)
SCALAR_BOOLEAN = DslType(Shape.SCALAR, Element.BOOLEAN)
SCALAR_INDCLASS = DslType(Shape.SCALAR, Element.INDCLASS)


class ArgKind(Enum):
    """Ограничение, которому должен удовлетворять один аргумент оператора."""

    FIELD_NUMBER = "a Field<Number>"
    NUMBER_SHAPED = "a Number (Field or Scalar)"
    SCALAR_NUMBER = "a constant Scalar<Number>"
    INDCLASS = "an IndClass selector"

    def accepts(self, t: DslType) -> bool:
        match self:
            case ArgKind.FIELD_NUMBER:
                return t.shape is Shape.FIELD and element_assignable(t.element, Element.NUMBER)
            case ArgKind.NUMBER_SHAPED:
                return element_assignable(t.element, Element.NUMBER)
            case ArgKind.SCALAR_NUMBER:
                return t.shape is Shape.SCALAR and element_assignable(t.element, Element.NUMBER)
            case ArgKind.INDCLASS:
                return t == SCALAR_INDCLASS


class ResultRule(Enum):
    """Правило вывода типа результата, если он не задан фиксированным типом."""

    SAME_SHAPE_AS_ARG0 = "same_shape_as_arg0"


@dataclass(frozen=True)
class Signature:
    """Сигнатура вызова встроенного оператора: обязательные аргументы, результат."""

    required: tuple[ArgKind, ...]
    result: DslType | ResultRule
    optional: tuple[ArgKind, ...] = ()

    def arity_label(self) -> str:
        lo = len(self.required)
        hi = lo + len(self.optional)
        return str(lo) if lo == hi else f"{lo}–{hi}"


INPUTS: dict[str, DslType] = {
    "open": FIELD_NUMBER,
    "high": FIELD_NUMBER,
    "low": FIELD_NUMBER,
    "close": FIELD_NUMBER,
    "volume": FIELD_NUMBER,
    "returns": FIELD_NUMBER,
    "vwap": FIELD_NUMBER,
    "cap": FIELD_NUMBER,
}

INDCLASS_LEVELS = ("sector", "industry", "subindustry")

_TIME_SERIES = (
    "delay",
    "delta",
    "ts_rank",
    "ts_min",
    "ts_max",
    "ts_argmax",
    "ts_argmin",
    "sum",
    "product",
    "stddev",
    "decay_linear",
)

OPERATORS: dict[str, Signature] = {
    # нелинейные поэлементные операции, сохраняющие форму
    "abs": Signature((ArgKind.NUMBER_SHAPED,), ResultRule.SAME_SHAPE_AS_ARG0),
    "log": Signature((ArgKind.NUMBER_SHAPED,), ResultRule.SAME_SHAPE_AS_ARG0),
    "sign": Signature((ArgKind.NUMBER_SHAPED,), ResultRule.SAME_SHAPE_AS_ARG0),
    # межинструментальные операции
    "rank": Signature((ArgKind.FIELD_NUMBER,), FIELD_NUMBER),
    "scale": Signature((ArgKind.FIELD_NUMBER,), FIELD_NUMBER, optional=(ArgKind.SCALAR_NUMBER,)),
    "indneutralize": Signature((ArgKind.FIELD_NUMBER, ArgKind.INDCLASS), FIELD_NUMBER),
    # x ^ a, показатель степени может быть Field или Scalar
    "signedpower": Signature((ArgKind.FIELD_NUMBER, ArgKind.NUMBER_SHAPED), FIELD_NUMBER),
    # min/max перегружены по второму аргументу: Field -> поэлементные бинарные
    # min/max, например #77 min(rank(..), Ts_Rank(..)); Scalar -> min/max
    # по временному окну, например #29 min(product(..), 5), то есть alias ts_*.
    # В обоих случаях результат — Field<Number>; фаза 3 выбирает реализацию
    # по тому, является ли второй аргумент константой.
    "min": Signature((ArgKind.FIELD_NUMBER, ArgKind.NUMBER_SHAPED), FIELD_NUMBER),
    "max": Signature((ArgKind.FIELD_NUMBER, ArgKind.NUMBER_SHAPED), FIELD_NUMBER),
    # временные ряды: поле и константное окно
    **{
        name: Signature((ArgKind.FIELD_NUMBER, ArgKind.SCALAR_NUMBER), FIELD_NUMBER)
        for name in _TIME_SERIES
    },
    # два поля и константное окно
    "correlation": Signature(
        (ArgKind.FIELD_NUMBER, ArgKind.FIELD_NUMBER, ArgKind.SCALAR_NUMBER), FIELD_NUMBER
    ),
    "covariance": Signature(
        (ArgKind.FIELD_NUMBER, ArgKind.FIELD_NUMBER, ArgKind.SCALAR_NUMBER), FIELD_NUMBER
    ),
}
