"""Ранжирует акции MOEX по медианному дневному обороту в рублях и выводит top N.

Разовый инструмент для фиксации происхождения списка; требует настоящий токен.
С его помощью можно заново получить пресеты вселенной инструментов, проверить
напечатанный рейтинг и затем зафиксировать верхние тикеры в
``backend/data/universe.py``. Напечатанное окно дат следует перенести в комментарий
там же, потому что зафиксированный список является итоговым артефактом, а этот
скрипт — только инструментом для его получения.

    uv run --env-file .env python -m scripts.rank_universe
"""

from __future__ import annotations

from datetime import date, timedelta

from backend.data.cache import DataCache
from backend.data.ranking import rank_by_turnover
from backend.data.tinvest.candles import CandlesClient
from backend.data.tinvest.client import TinvestClient
from backend.data.tinvest.instruments import InstrumentsClient

# Скользящее окно примерно в один год, заканчивающееся сегодня, поэтому обновление
# всегда использует актуальные данные. Конкретные даты печатаются ниже; при фиксации
# списка их нужно записать в universe.py.
WINDOW_END = date.today()
WINDOW_START = WINDOW_END - timedelta(days=365)
TOP_N = 50


def main() -> None:
    client = TinvestClient.from_env()
    instruments = InstrumentsClient(client, cache=DataCache())
    candles = CandlesClient(client)

    ranks = rank_by_turnover(instruments, candles, WINDOW_START, WINDOW_END)
    print(
        f"Ranked {len(ranks)} RUB MOEX shares by median daily turnover "
        f"({WINDOW_START}..{WINDOW_END}). Top {TOP_N}:\n"
    )
    for position, rank in enumerate(ranks[:TOP_N], start=1):
        turnover_m = rank.median_turnover / 1e6
        print(f"{position:3} {rank.ticker:8} {turnover_m:12,.1f}M RUB  {rank.days:4}d  {rank.name}")

    top = tuple(rank.ticker for rank in ranks[:TOP_N])
    print("\nFreeze into universe.py (_TOP50_MOEX):\n")
    print(top)


if __name__ == "__main__":
    main()
