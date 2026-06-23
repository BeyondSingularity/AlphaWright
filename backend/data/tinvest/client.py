"""Общее подключение к T-Invest.

Все компоненты из :mod:`backend.data.tinvest` обращаются к брокеру через этот
модуль. ``TinvestClient`` хранит токен и адрес подключения, а также выдает объект
``Services`` из SDK через context manager. Небольшая точка интеграции упрощает
модульное тестирование клиентов instruments и candles: тест подменяет
:meth:`TinvestClient.connect`, возвращает fake ``Services`` и не выполняет сетевых
запросов или реальных вызовов SDK.

Мы сознательно используем синхронный ``Client`` из SDK. Слои выше data layer:
evaluator, portfolio и backtest — являются синхронными вычислениями. Асинхронный
входной слой заставил бы поднимать async-подход выше без практической пользы,
поскольку данные кэшируются после первой загрузки.
("Phase 1 shape").

Импорт выполняется из ``t_tech.invest.grpc`` — актуального клиента SDK. Верхнеуровневые
``t_tech.invest.Client`` и агрегатор ``Services`` устарели начиная с версии SDK 1.0.0.
Клиенты из ``grpc`` являются поддерживаемым вариантом и отдельно выделяют
``SandboxClient``, который используется в Phase 8.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass

from t_tech.invest.grpc import Client
from t_tech.invest.grpc.utils.grpc_services import Services

#: Переменная окружения с T-Invest API-токеном пользователя.
TOKEN_ENV_VAR = "TINVEST_TOKEN"


class MissingTokenError(RuntimeError):
    """Возникает, если T-Invest токен недоступен и подключение открыть нельзя."""

    def __init__(self) -> None:
        super().__init__(
            f"No T-Invest token found. Set the {TOKEN_ENV_VAR} environment variable "
            "to a token from https://www.tbank.ru/invest/settings/api/."
        )


@dataclass(frozen=True)
class TinvestConfig:
    """Настройки подключения.

    ``target`` задает gRPC endpoint. Значение ``None`` означает endpoint по умолчанию
    из SDK: production market data. Для Phase 1 этого достаточно, поскольку чтение
    свечей и инструментов не требует sandbox-счета.
    """

    token: str
    target: str | None = None
    app_name: str = "alphawright"


class TinvestClient:
    """Управляет подключением к брокеру и выдает объект ``Services`` из SDK."""

    def __init__(self, config: TinvestConfig) -> None:
        self._config = config

    @classmethod
    def from_env(cls, *, target: str | None = None) -> TinvestClient:
        """Создает клиент из переменной окружения ``TINVEST_TOKEN``."""
        token = os.environ.get(TOKEN_ENV_VAR)
        if not token:
            raise MissingTokenError
        return cls(TinvestConfig(token=token, target=target))

    @contextmanager
    def connect(self) -> Iterator[Services]:
        """Открывает подключение и передает объект ``Services`` из SDK.

        Пример использования::

            with client.connect() as services:
                services.instruments.shares(...)
                services.get_all_candles(...)
        """
        with Client(
            self._config.token,
            target=self._config.target,
            app_name=self._config.app_name,
        ) as services:
            yield services
