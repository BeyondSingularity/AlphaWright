"""Пользовательская документация словаря DSL: краткие двуязычные описания
и пример использования для каждого встроенного оператора и входа, а также
для особых атомарных форм (``advN``, ``IndClass.<level>``).

Это **единый источник** таких описаний. Его используют и prompts для LLM
(:mod:`backend.llm.prompts`), и endpoint ``GET /api/dsl/vocabulary``, поэтому
подсказки при наведении в редакторе не расходятся с тем, что передаётся модели.
Структурная часть — число аргументов, типы аргументов и результата — остаётся
в :mod:`backend.dsl.signatures`; этот модуль добавляет только пользовательское
пояснение и пример, а также формирует компактную сигнатуру типа для отображения
по таблицам сигнатур.

Русский текст рассчитан на начинающих пользователей: это продуктовый текст
для интерфейса, где русский язык используется по умолчанию, а не внутренняя
документация проекта.
"""

from __future__ import annotations

from dataclasses import dataclass

from backend.dsl.signatures import OPERATORS, ArgKind, DslType


@dataclass(frozen=True)
class Meaning:
    """Краткое однострочное описание на двух поддерживаемых языках: EN и RU."""

    en: str
    ru: str


@dataclass(frozen=True)
class OperatorDoc:
    """Пользовательское описание оператора: двуязычное пояснение и пример использования."""

    meaning: Meaning
    example: str


@dataclass(frozen=True)
class InputDoc:
    """Пользовательское описание одного именованного входа."""

    meaning: Meaning


@dataclass(frozen=True)
class SpecialForm:
    """Параметрическая или точечная атомарная форма без обычного имени
    (``advN``, ``IndClass.<level>``).
    """

    form: str
    meaning: Meaning
    example: str


OPERATOR_DOCS: dict[str, OperatorDoc] = {
    "abs": OperatorDoc(
        Meaning("Absolute value (element-wise).", "Модуль (поэлементно)."), "abs(returns)"
    ),
    "log": OperatorDoc(
        Meaning("Natural logarithm (element-wise).", "Натуральный логарифм (поэлементно)."),
        "log(volume)",
    ),
    "sign": OperatorDoc(
        Meaning("Sign: -1, 0 or +1 (element-wise).", "Знак: -1, 0 или +1 (поэлементно)."),
        "sign(close - open)",
    ),
    "rank": OperatorDoc(
        Meaning(
            "Ranks the instruments against each other on each day — the lowest value scores "
            "near 0, the highest near 1.",
            "Сравнивает бумаги между собой в пределах каждого дня: у наименьшего значения "
            "ранг около 0, у наибольшего — около 1.",
        ),
        "rank(close)",
    ),
    "scale": OperatorDoc(
        Meaning(
            "Rescales so the sum of absolute values equals a (default 1).",
            "Масштабирует так, чтобы сумма модулей равнялась a (по умолчанию 1).",
        ),
        "scale(close, 2)",
    ),
    "indneutralize": OperatorDoc(
        Meaning(
            "Removes each industry group's average from x, leaving only the within-group "
            "differences.",
            "Вычитает из x среднее по его отраслевой группе, оставляя только различия внутри "
            "группы.",
        ),
        "indneutralize(returns, IndClass.sector)",
    ),
    "signedpower": OperatorDoc(
        Meaning(
            "Sign-preserving power: sign(x) · |x|^a.",
            "Степень с сохранением знака: sign(x) · |x|^a.",
        ),
        "signedpower(returns, 2)",
    ),
    "min": OperatorDoc(
        Meaning(
            "Element-wise min(x, y) if the 2nd argument is another series; the rolling min "
            "over d days if it's a number.",
            "Поэлементный min(x, y), если 2-й аргумент — тоже ряд значений; "
            "иначе min по скользящему окну в d дней.",
        ),
        "min(close, open), min(close, 5)",
    ),
    "max": OperatorDoc(
        Meaning(
            "Element-wise max(x, y) if the 2nd argument is another series; the rolling max "
            "over d days if it's a number.",
            "Поэлементный max(x, y), если 2-й аргумент — тоже ряд значений; "
            "иначе max по скользящему окну в d дней.",
        ),
        "max(close, open), max(close, 5)",
    ),
    "delay": OperatorDoc(
        Meaning("The value x had d days ago.", "Значение x d дней назад."), "delay(close, 5)"
    ),
    "delta": OperatorDoc(
        Meaning(
            "Change in x over d days: x - delay(x, d).",
            "Изменение x за d дней: x - delay(x, d).",
        ),
        "delta(close, 5)",
    ),
    "ts_rank": OperatorDoc(
        Meaning(
            "Ranks today's value against the same instrument's last d days (near 1 = a d-day "
            "high).",
            "Ранжирует сегодняшнее значение относительно последних d дней той же бумаги "
            "(около 1 — максимум за d дней).",
        ),
        "ts_rank(close, 10)",
    ),
    "ts_min": OperatorDoc(
        Meaning("Lowest value over the last d days.", "Минимум за последние d дней."),
        "ts_min(low, 10)",
    ),
    "ts_max": OperatorDoc(
        Meaning("Highest value over the last d days.", "Максимум за последние d дней."),
        "ts_max(high, 10)",
    ),
    "ts_argmax": OperatorDoc(
        Meaning(
            "How many days ago (0..d-1) the d-day maximum occurred (today = 0).",
            "Сколько дней назад (0..d-1) был максимум за d дней (сегодня = 0).",
        ),
        "ts_argmax(close, 10)",
    ),
    "ts_argmin": OperatorDoc(
        Meaning(
            "How many days ago (0..d-1) the d-day minimum occurred (today = 0).",
            "Сколько дней назад (0..d-1) был минимум за d дней (сегодня = 0).",
        ),
        "ts_argmin(close, 10)",
    ),
    "sum": OperatorDoc(
        Meaning("Sum over the last d days (rolling).", "Сумма за последние d дней (скользящая)."),
        "sum(returns, 5)",
    ),
    "product": OperatorDoc(
        Meaning(
            "Product over the last d days (rolling).",
            "Произведение за последние d дней (скользящее).",
        ),
        "product(returns, 5)",
    ),
    "stddev": OperatorDoc(
        Meaning(
            "Sample standard deviation over the last d days (rolling).",
            "Выборочное стандартное отклонение за последние d дней.",
        ),
        "stddev(returns, 20)",
    ),
    "decay_linear": OperatorDoc(
        Meaning(
            "Weighted moving average over d days, weighting the most recent days most.",
            "Взвешенное скользящее среднее за d дней — последние дни имеют больший вес.",
        ),
        "decay_linear(close, 10)",
    ),
    "correlation": OperatorDoc(
        Meaning(
            "Rolling Pearson correlation of x and y over the last d days.",
            "Скользящая корреляция Пирсона x и y за последние d дней.",
        ),
        "correlation(close, volume, 10)",
    ),
    "covariance": OperatorDoc(
        Meaning(
            "Rolling sample covariance of x and y over the last d days.",
            "Скользящая выборочная ковариация x и y за последние d дней.",
        ),
        "covariance(close, volume, 10)",
    ),
}


INPUT_DOCS: dict[str, InputDoc] = {
    "open": InputDoc(Meaning("Daily open price.", "Цена открытия (за день).")),
    "high": InputDoc(Meaning("Daily high price.", "Максимальная цена за день.")),
    "low": InputDoc(Meaning("Daily low price.", "Минимальная цена за день.")),
    "close": InputDoc(Meaning("Daily close price.", "Цена закрытия (за день).")),
    "volume": InputDoc(
        Meaning("Daily trading volume, in shares.", "Дневной объём торгов в штуках (акциях).")
    ),
    "returns": InputDoc(
        Meaning(
            "Daily return: close / delay(close, 1) - 1.",
            "Дневная доходность: close / delay(close, 1) - 1.",
        )
    ),
    "vwap": InputDoc(
        Meaning(
            "A proxy for the volume-weighted average price (VWAP): (high + low + close) / 3.",
            "Приближение VWAP — средневзвешенной по объёму цены: (high + low + close) / 3.",
        )
    ),
    "cap": InputDoc(
        Meaning(
            "Market capitalization: shares outstanding × close.",
            "Рыночная капитализация: число акций в обращении × close.",
        )
    ),
}


SPECIAL_FORMS: tuple[SpecialForm, ...] = (
    SpecialForm(
        "advN",
        Meaning(
            "Average daily ruble turnover over N days, e.g. adv20 (N a positive integer).",
            "Среднедневной оборот в рублях за N дней, напр. adv20 (N — целое положительное).",
        ),
        "adv20",
    ),
    SpecialForm(
        "IndClass.<level>",
        Meaning(
            "Industry classifier for grouping; level is one of sector, industry, subindustry "
            "(used only as indneutralize's 2nd argument).",
            "Отраслевой классификатор для группировки; уровень — sector, industry или subindustry "
            "(только как 2-й аргумент indneutralize).",
        ),
        "IndClass.sector",
    ),
)


_ARG_TOKEN: dict[ArgKind, str] = {
    ArgKind.FIELD_NUMBER: "Field",
    ArgKind.NUMBER_SHAPED: "Number",
    ArgKind.SCALAR_NUMBER: "Scalar",
    ArgKind.INDCLASS: "IndClass",
}


def render_signature(name: str) -> str:
    """Компактная сигнатура типа для отображения, например
    ``delay(Field, Scalar) → Field<Number>``.

    Строится по таблицам сигнатур, поэтому остаётся согласованной с проверкой типов.
    Необязательные аргументы в конце показываются в квадратных скобках; операции,
    сохраняющие форму входа, отображаются как ``→ same shape as the input``.
    """
    sig = OPERATORS[name]
    parts = [_ARG_TOKEN[arg] for arg in sig.required]
    parts.extend(f"[{_ARG_TOKEN[arg]}]" for arg in sig.optional)
    result = str(sig.result) if isinstance(sig.result, DslType) else "same shape as the input"
    return f"{name}({', '.join(parts)}) → {result}"
