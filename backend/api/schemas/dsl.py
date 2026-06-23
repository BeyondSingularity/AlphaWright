"""Схемы ответов для эндпоинта словаря DSL.

Это статические публичные справочные данные, которые редактор использует для
подсветки синтаксиса, автодополнения и подсказок при наведении. Описания
возвращаются на двух языках, RU и EN; frontend выбирает активную локаль.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class Meaning(BaseModel):
    """Краткое описание на двух поддерживаемых языках."""

    ru: str
    en: str


class OperatorDocOut(BaseModel):
    """Один оператор: арность, компактная сигнатура типа, описание на двух языках и пример."""

    name: str
    arity: str
    signature: str
    meaning: Meaning
    example: str


class InputDocOut(BaseModel):
    """Один именованный входной параметр, например ``close``."""

    name: str
    meaning: Meaning


class SpecialFormOut(BaseModel):
    """Параметризованная или точечная форма без простого имени: ``advN``, ``IndClass.<level>``."""

    form: str
    meaning: Meaning
    example: str


class VocabularyOut(BaseModel):
    """Полный встроенный словарь DSL."""

    operators: list[OperatorDocOut]
    inputs: list[InputDocOut]
    indclass_levels: list[str]
    special_forms: list[SpecialFormOut]


class PreviewRequest(BaseModel):
    """Формула для вычисления на фиксированной синтетической выборке."""

    formula: str = Field(min_length=1)


class PreviewOut(BaseModel):
    """Результат preview-запуска: оси выборки, использованные входные данные и выходной сигнал.

    Матрицы имеют форму ``T × N``: строки соответствуют ``timestamps``, столбцы —
    ``tickers``. Значение ``null`` обозначает ячейку без конечного числового значения,
    например первые строки окна до накопления достаточного числа наблюдений.
    Поле ``sectors`` соответствует ``tickers`` и присутствует только для формул
    с группировкой по секторам, например ``indneutralize`` или ``IndClass``.
    """

    timestamps: list[str]
    tickers: list[str]
    inputs: dict[str, list[list[float | None]]]
    signal: list[list[float | None]]
    sectors: list[str] | None = None
