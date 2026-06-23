"""Набор инструментов, на котором оценивается стратегия: ось N.

Межинструментальный оператор вроде ``rank(close)`` означает: «ранжировать каждую
акцию относительно *остальных* в момент времени t». Такой расчёт не имеет смысла,
пока не зафиксировано, *какие именно* акции участвуют в сравнении. Набор
инструментов даёт этот ответ, поэтому он является обязательным входом для
каждого back-test.

Предустановленные наборы по замыслу являются **статичными** списками:
фиксированный состав воспроизводим, не содержит
заглядывания в будущее и смещения выживших, а пользователь без специальных
знаний может выбрать ``top30_moex``, не зная, что такое FIGI. Для более опытного
пользователя остаётся возможность передать собственный список тикеров. Оба
варианта приводятся к одному результату: конкретному списку инструментов.

Состав ниже **получен из данных**, а не выбран вручную: это 50 рублёвых акций
MOEX с наибольшим медианным дневным оборотом в рублях за фиксированное годовое
окно. Список формируется скриптом ``scripts/rank_universe.py``
(см. :mod:`backend.data.ranking`). Для обновления нужно повторно запустить этот
скрипт и вставить результат сюда; интеграционный тест
``test_all_preset_tickers_resolve`` проверяет, что каждый тикер всё ещё доступен
на MOEX.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

# 50 рублёвых акций MOEX с наибольшим медианным дневным оборотом в рублях
# Список получен через scripts/rank_universe.py.
_TOP50_MOEX: tuple[str, ...] = (
    # --- первые 10 ---
    "SBER",
    "GAZP",
    "T",
    "VTBR",
    "LKOH",
    "NVTK",
    "GMKN",
    "YDEX",
    "PLZL",
    "ROSN",
    # --- следующие 20 (→ top 30) ---
    "X5",
    "SMLT",
    "OZON",
    "AFLT",
    "TATN",
    "AFKS",
    "SNGSP",
    "PIKK",
    "MAGN",
    "RUAL",
    "CHMF",
    "MGNT",
    "VKCO",
    "NLMK",
    "MOEX",
    "SVCB",
    "MTSS",
    "TRNFP",
    "SBERP",
    "SNGS",
    # --- следующие 20 (→ top 50) ---
    "MTLR",
    "ALRS",
    "PHOR",
    "HEAD",
    "UGLD",
    "IRAO",
    "DOMRF",
    "RNFT",
    "WUSH",
    "POSI",
    "SIBN",
    "RTKM",
    "TATNP",
    "FLOT",
    "RAGR",
    "UPRO",
    "ENPG",
    "EUTR",
    "BSPB",
    "ASTR",
)

PRESETS: dict[str, tuple[str, ...]] = {
    "top10_moex": _TOP50_MOEX[:10],
    "top30_moex": _TOP50_MOEX[:30],
    "top50_moex": _TOP50_MOEX[:50],
}


class UnknownUniverseError(KeyError):
    """Возникает, если имя предустановленного набора не распознано."""

    def __init__(self, name: str) -> None:
        self.name = name
        super().__init__(
            f"Unknown universe preset {name!r}. Known presets: {', '.join(sorted(PRESETS))}."
        )


@dataclass(frozen=True)
class Universe:
    """Именованный набор тикеров — ось инструментов в back-test."""

    name: str
    tickers: tuple[str, ...]


def resolve_universe(spec: str | Sequence[str]) -> Universe:
    """Преобразует описание набора инструментов в конкретный :class:`Universe`.

    ``spec`` — это либо имя предустановленного набора, например ``"top30_moex"``,
    либо явная последовательность тикеров, то есть пользовательский набор.
    """
    if isinstance(spec, str):
        try:
            return Universe(name=spec, tickers=PRESETS[spec])
        except KeyError:
            raise UnknownUniverseError(spec) from None
    tickers = tuple(spec)
    if not tickers:
        raise ValueError("A custom universe must contain at least one ticker.")
    return Universe(name="custom", tickers=tickers)
