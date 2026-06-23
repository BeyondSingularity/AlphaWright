"""Вспомогательные средства для API-тестов: синтетический загрузчик рыночных данных и быстрые
функции аутентификации.

:class:`FakeLoader` позволяет тестам бэктеста запускать весь вычислительный стек
на детерминированных данных в памяти: компиляция -> вычисление -> бэктест ->
сохранение. При этом не используются сеть и настоящий T-Invest токен, потому что
загрузчик устанавливается через переопределение зависимости ``get_market_data_loader``.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Any

import numpy as np
import pandas as pd
from fastapi.testclient import TestClient

from backend.data.market_data import MarketData
from backend.data.tinvest.instruments import InstrumentInfo
from backend.data.universe import resolve_universe


def make_market_data(
    n_days: int = 8, tickers: tuple[str, ...] = ("AAA", "BBB", "CCC")
) -> MarketData:
    """Небольшой полностью заполненный ``MarketData`` без NaN, пригодный для бэктеста."""
    n = len(tickers)
    idx = pd.bdate_range("2022-01-03", periods=n_days)
    rng = np.random.default_rng(0)
    close = 100.0 + np.cumsum(rng.normal(0.0, 1.0, (n_days, n)), axis=0)
    return MarketData(
        timestamps=idx,
        tickers=tickers,
        figis=tuple(f"FIGI_{t}" for t in tickers),
        sectors=tuple(("financial", "energy", "it", "materials")[i % 4] for i in range(n)),
        issue_sizes=tuple(1_000_000 for _ in range(n)),
        lot_sizes=tuple(1 for _ in range(n)),
        open=close * 0.99,
        high=close * 1.02,
        low=close * 0.98,
        close=close,
        volume=rng.uniform(1_000.0, 5_000.0, (n_days, n)),
    )


class FakeMinuteArchive:
    """Замена ``MinuteArchive``: возвращает закрытие каждого дня как цену на 10:05."""

    def __init__(self, md: MarketData) -> None:
        self.md = md

    def read(self, _tickers: Any, _start: date, _end: date) -> pd.DataFrame:
        return pd.DataFrame(self.md.close, index=self.md.timestamps, columns=list(self.md.tickers))


class FakeLoader:
    """Замена ``MarketDataLoader``: возвращает подготовленные данные и игнорирует аргументы."""

    def __init__(self, md: MarketData) -> None:
        self.md = md

    def load(self, universe: Any, start: date, end: date) -> MarketData:
        # Повторяем первый шаг настоящего загрузчика, чтобы неизвестный пресет все еще
        # вызывал UnknownUniverseError, который API преобразует в 422. Затем возвращаем
        # подготовленные данные.
        resolve_universe(universe)
        return self.md

    def resolve(self, universe: Any) -> list[InstrumentInfo]:
        # Подготовленная вселенная: по всем инструментам разрешены короткие позиции,
        # поэтому проверка shortable проходит.
        resolve_universe(universe)
        return [
            InstrumentInfo(
                figi=f"FIGI_{t}",
                uid=f"uid-{t}",
                ticker=t,
                name=t,
                currency="rub",
                lot=1,
                sector="financial",
                issue_size=1_000_000,
                short_enabled=True,
            )
            for t in self.md.tickers
        ]


def username_for(email: str) -> str:
    """Допустимое имя пользователя в форме DSL-идентификатора, полученное из лок. части email."""
    cleaned = re.sub(r"\W", "_", email.split("@")[0]).lower()
    return cleaned if cleaned[:1].isalpha() or cleaned[:1] == "_" else f"u_{cleaned}"


def register(
    client: TestClient, email: str, password: str = "password123", username: str | None = None
) -> None:
    body = {"username": username or username_for(email), "email": email, "password": password}
    resp = client.post("/api/auth/register", json=body)
    assert resp.status_code == 201, resp.text


def login(client: TestClient, email: str, password: str = "password123") -> dict[str, str]:
    resp = client.post("/api/auth/login", data={"username": email, "password": password})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def register_and_login(
    client: TestClient,
    email: str = "user@example.com",
    password: str = "password123",
    username: str | None = None,
) -> dict[str, str]:
    register(client, email, password, username)
    return login(client, email, password)
