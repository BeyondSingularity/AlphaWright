"""Инструменты: сопоставление ticker ↔ FIGI и базовые сведения об акциях.

Пользователь указывает акцию по **тикеру** (например, ``SBER``), а T-Invest API
идентифицирует инструмент по **FIGI**. Этот модуль связывает два способа
идентификации и содержит недорогой кэшируемый поиск, который используется
за предустановленными наборами universe: такой набор остается списком тикеров
до тех пор, пока каждый тикер не будет сопоставлен с торгуемым инструментом.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

import pandas as pd
from t_tech.invest.grpc.instruments import InstrumentsRequest, InstrumentStatus, RealExchange

from backend.data.cache import DataCache
from backend.data.tinvest.client import TinvestClient

#: Имя таблицы с инструментами в DataCache.
_INSTRUMENTS_TABLE = "moex_shares"
_FRAME_COLUMNS = [
    "figi",
    "uid",
    "ticker",
    "name",
    "currency",
    "lot",
    "sector",
    "issue_size",
    "short_enabled",
]


class TickerNotFoundError(LookupError):
    """Возникает, если один или несколько тикеров не найдены среди акций MOEX."""

    def __init__(self, tickers: Sequence[str]) -> None:
        self.tickers = tuple(tickers)
        super().__init__(f"Ticker(s) not found among MOEX shares: {', '.join(self.tickers)}")


@dataclass(frozen=True)
class InstrumentInfo:
    """Минимальный набор сведений об инструменте, необходимый слою данных.

    ``sector`` и ``issue_size`` — справочные поля, которые нельзя получить из OHLCV.
    Они передаются в evaluator: ``sector`` содержит категорию в нижнем регистре
    или ``""``, если сектор неизвестен, и используется в ``indneutralize``.
    ``issue_size`` содержит общее число выпущенных акций и нужен для расчета
    рыночной капитализации ``cap = issue_size × close``. ``short_enabled`` показывает,
    разрешает ли брокер непокрытую продажу. Live forward-test отклоняет universe
    с инструментами, недоступными для short, поскольку долларово-нейтральный портфель
    должен открывать короткие позиции по нижней части сигнала. ``uid`` — UUID
    инструмента, по которому скачивается архив минутных свечей. Здесь хранятся
    только исходные значения без дополнительных вычислений.
    """

    figi: str
    uid: str
    ticker: str
    name: str
    currency: str
    lot: int
    sector: str
    issue_size: int
    short_enabled: bool


class InstrumentsClient:
    """Получает список акций MOEX и сопоставляет тикеры с инструментами, используя кэш."""

    def __init__(self, client: TinvestClient, *, cache: DataCache | None = None) -> None:
        self._client = client
        self._cache = cache
        self._by_ticker: dict[str, InstrumentInfo] | None = None

    def moex_shares(self, *, force_refresh: bool = False) -> list[InstrumentInfo]:
        """Возвращает все акции MOEX, используя кэш при наличии данных."""
        if not force_refresh and self._cache is not None:
            table = self._cache.get_table(_INSTRUMENTS_TABLE)
            if table is not None:
                try:
                    return _from_frame(table)
                except AttributeError:
                    pass  # Кэш был записан до добавления новой колонки
        shares = self._fetch_moex_shares()
        if self._cache is not None:
            self._cache.put_table(_INSTRUMENTS_TABLE, _to_frame(shares))
        return shares

    def by_ticker(self, *, force_refresh: bool = False) -> dict[str, InstrumentInfo]:
        """Сопоставление тикера с инструментом, кэшируемое на время жизни клиента."""
        if self._by_ticker is None or force_refresh:
            self._by_ticker = {
                info.ticker: info for info in self.moex_shares(force_refresh=force_refresh)
            }
        return self._by_ticker

    def resolve(self, tickers: Iterable[str]) -> list[InstrumentInfo]:
        """Сопоставляет тикеры с инструментами, сохраняя порядок; при любом пропуске -- ошибкa"""
        mapping = self.by_ticker()
        resolved: list[InstrumentInfo] = []
        missing: list[str] = []
        for ticker in tickers:
            info = mapping.get(ticker)
            if info is None:
                missing.append(ticker)
            else:
                resolved.append(info)
        if missing:
            raise TickerNotFoundError(missing)
        return resolved

    def figi_for(self, ticker: str) -> str:
        return self.resolve([ticker])[0].figi

    def _fetch_moex_shares(self) -> list[InstrumentInfo]:
        with self._client.connect() as services:
            response = services.instruments.shares(
                InstrumentsRequest(instrument_status=InstrumentStatus.INSTRUMENT_STATUS_BASE),
            )
        return [
            InstrumentInfo(
                figi=share.figi,
                uid=share.uid,
                ticker=share.ticker,
                name=share.name,
                currency=share.currency,
                lot=share.lot,
                sector=share.sector,
                issue_size=share.issue_size,
                short_enabled=share.short_enabled_flag,
            )
            for share in response.instruments
            if share.real_exchange == RealExchange.REAL_EXCHANGE_MOEX
        ]


def _to_frame(instruments: list[InstrumentInfo]) -> pd.DataFrame:
    return pd.DataFrame(
        [
            (
                i.figi,
                i.uid,
                i.ticker,
                i.name,
                i.currency,
                i.lot,
                i.sector,
                i.issue_size,
                i.short_enabled,
            )
            for i in instruments
        ],
        columns=_FRAME_COLUMNS,
    )


def _from_frame(frame: pd.DataFrame) -> list[InstrumentInfo]:
    return [
        InstrumentInfo(
            figi=str(row.figi),
            uid=str(row.uid),
            ticker=str(row.ticker),
            name=str(row.name),
            currency=str(row.currency),
            lot=int(row.lot),
            sector=str(row.sector),
            issue_size=int(row.issue_size),
            short_enabled=bool(row.short_enabled),
        )
        for row in frame.itertuples(index=False)
    ]
