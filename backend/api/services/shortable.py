"""Преобразование universe в список инструментов с проверкой short только там, где она нужна.

Долларово-нейтральный портфель должен открывать short по нижней части сигнала.
На разных этапах это ограничение применяется по-разному, поэтому вся политика
проверки собрана в одном месте:

- **Preset** (например, ``"top30_moex"``) возвращается полностью, включая инструменты,
  недоступные для short. Replay моделирует такие короткие позиции самостоятельно:
  брокер не участвует в его цикле, а прогретый cache покрывает весь preset. Live
  forward-test передает проверку **брокеру**: если short по инструменту недоступен,
  брокер отклоняет заявку на этапе исполнения. Шаг исполнения записывает это в лог
  и пропускает такую заявку; на следующий день состояние корректируется через diff.
- **Пользовательский список** является явным выбором пользователя, поэтому любой
  тикер, недоступный для short, отклоняется заранее с понятным ответом ``422``.
  Кроме того, для replay по такому инструменту все равно не было бы прогретой
  цены исполнения на 10:05.
"""

from __future__ import annotations

from fastapi import HTTPException

from backend.data.market_data import MarketDataLoader
from backend.data.tinvest.instruments import InstrumentInfo


def resolve_tradeable(loader: MarketDataLoader, universe: str | list[str]) -> list[InstrumentInfo]:
    """Преобразует ``universe`` в список инструментов.

    Пользовательский список с тикерами, недоступными для short, отклоняется с ``422``.
    Preset возвращается полностью; доступность short проверяется на следующих этапах.
    """
    infos = loader.resolve(universe)
    if isinstance(universe, list):  # Явный список тикеров, выбранный пользователем.
        non_shortable = [info.ticker for info in infos if not info.short_enabled]
        if non_shortable:
            raise HTTPException(
                422,
                f"These tickers can't be shorted: {', '.join(non_shortable)}. A dollar-neutral "
                "test must short its bottom leg — remove them or use a preset.",
            )
    return infos
