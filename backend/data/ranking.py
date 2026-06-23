"""Формирование предустановленных наборов инструментов по данным:
ранжирование акций MOEX по ликвидности.

Это разовый служебный инструмент для воспроизводимого формирования списка,
а не часть исполняемого конвейера back-test. Он создаёт зафиксированные списки
тикеров, сохранённые в :mod:`backend.data.universe`, чтобы предустановленные
наборы были получены из данных, а не выбраны вручную. При этом они остаются
статичными: воспроизводимыми и без заглядывания в будущее. Запуск выполняется
через ``scripts/rank_universe.py``; выведенный результат затем фиксируется в коде.

Прокси ликвидности: **медианный дневной оборот в рублях** за выбранное окно,
где оборот дня равен ``close × volume × lot``. Объём в свечах T-Invest указан
в лотах, поэтому в расчёт включается размер лота. Используется медиана, а не
сумма или среднее: она устойчива к разовым всплескам, поэтому один день крупной
блочной сделки не поднимет в рейтинге обычно малоликвидную акцию. Ранжируются
только акции, номинированные в RUB, чтобы обороты были сопоставимы без пересчёта
валют.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import pandas as pd

from backend.data.tinvest.candles import CandlesClient
from backend.data.tinvest.instruments import InstrumentsClient

RUB = "rub"


@dataclass(frozen=True)
class TurnoverRank:
    """Оценка ликвидности одного инструмента."""

    ticker: str
    figi: str
    name: str
    median_turnover: float
    days: int  # число торговых дней, наблюдавшихся в выбранном окне


def median_daily_turnover(frame: pd.DataFrame, lot: int) -> tuple[float, int]:
    """Возвращает ``(медианный дневной оборот в рублях, число дней)`` для одного OHLCV-фрейма.

    Дневной оборот рассчитывается как ``close × volume × lot``. Пустой фрейм получает
    оценку 0 за 0 дней.
    """
    if frame.empty:
        return (0.0, 0)
    turnover = frame["close"] * frame["volume"] * lot
    return (float(turnover.median()), int(len(turnover)))


def rank_by_turnover(
    instruments: InstrumentsClient,
    candles: CandlesClient,
    start: date,
    end: date,
    *,
    min_days: int = 40,
) -> list[TurnoverRank]:
    """Ранжирует все акции в рублях MOEX по медианному дневному обороту за [start, end].

    Акции, торговавшиеся менее min_days дней в выбранном окне, исключаются:
    для них оценка слишком нестабильна. При этом недавно размещённые, но ликвидные
    бумаги всё ещё могут попасть в выборку. Результат отсортирован по обороту
    по убыванию.
    """
    ranks: list[TurnoverRank] = []
    for info in instruments.moex_shares():
        if info.currency != RUB:
            continue
        try:
            frame = candles.daily(info.figi, start, end)
        except Exception:  # один проблемный инструмент не должен прерывать всё ранжирование
            continue
        turnover, days = median_daily_turnover(frame, info.lot)
        if days >= min_days:
            ranks.append(
                TurnoverRank(
                    ticker=info.ticker,
                    figi=info.figi,
                    name=info.name,
                    median_turnover=turnover,
                    days=days,
                )
            )
    ranks.sort(key=lambda rank: rank.median_turnover, reverse=True)
    return ranks
