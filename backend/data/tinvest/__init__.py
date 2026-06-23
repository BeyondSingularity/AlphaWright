"""Компактные специализированные обертки над официальным SDK T-Invest (``t_tech.invest``).

В предыдущей версии работа с инструментами, свечами, заявками и портфелем была
сосредоточена в одном классе на 401 строку. В текущей реализации ответственность
разделена между отдельными модулями: ``instruments`` и ``candles`` используются
для получения исторических данных при бэктестировании, а ``sandbox`` содержит
операции изменения состояния — работу со счетом, заявками и портфелем, необходимые
для прямого тестирования стратегии. Общие низкоуровневые средства, включая работу
со временем в московском часовом поясе и преобразование ``Quotation``/``MoneyValue``,
вынесены в модуль :mod:`._common`.
"""

from backend.data.tinvest.candles import CandlesClient
from backend.data.tinvest.client import MissingTokenError, TinvestClient, TinvestConfig
from backend.data.tinvest.instruments import InstrumentInfo, InstrumentsClient, TickerNotFoundError
from backend.data.tinvest.sandbox import Holding, OrderResult, Portfolio, SandboxClient

__all__ = [
    "CandlesClient",
    "Holding",
    "InstrumentInfo",
    "InstrumentsClient",
    "MissingTokenError",
    "OrderResult",
    "Portfolio",
    "SandboxClient",
    "TickerNotFoundError",
    "TinvestClient",
    "TinvestConfig",
]
