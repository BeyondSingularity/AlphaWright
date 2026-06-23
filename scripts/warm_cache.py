"""Предварительно прогревает кэш данных для предустановленных вселенных инструментов.

Endpoint бэктеста выполняется синхронно, поэтому первая загрузка заданной пары
вселенная+диапазон обращается к T-Invest по сети и работает медленно: десятки
секунд на холодном кэше. Предустановленные вселенные статичны и известны заранее,
поэтому их можно прогреть до использования. После этого каждый бэктест, который
непрофильный пользователь запускает на пресете, обслуживается из локального кэша
и выполняется быстро. Пользовательский список тикеров, не покрытый этим скриптом,
по-прежнему будет загружаться из холодного кэша при первом использовании.

Запуск с токеном в окружении::

    uv run --env-file .env python -m scripts.warm_cache
"""

from __future__ import annotations

from datetime import date, timedelta

from backend.data.cache import DataCache
from backend.data.market_data import MarketDataLoader
from backend.data.tinvest.candles import CandlesClient
from backend.data.tinvest.client import TinvestClient
from backend.data.tinvest.instruments import InstrumentsClient
from backend.data.universe import PRESETS

#: Объем истории для прогрева: самый широкий диапазон, который обычно нужен бэктесту на пресете.
WARM_YEARS = 5


def main() -> None:
    client = TinvestClient.from_env()
    cache = DataCache()
    loader = MarketDataLoader(
        InstrumentsClient(client, cache=cache), CandlesClient(client, cache=cache)
    )
    end = date.today()
    start = end - timedelta(days=WARM_YEARS * 365)
    # Сначала прогреваем самый широкий пресет. Более узкие пресеты являются его
    # префиксами, поэтому их инструменты уже будут в кэше и загрузятся сразу.
    for name in sorted(PRESETS, key=lambda n: -len(PRESETS[n])):
        md = loader.load(name, start, end)
        print(f"warmed {name}: {md.shape[0]} days × {md.shape[1]} instruments")


if __name__ == "__main__":
    main()
