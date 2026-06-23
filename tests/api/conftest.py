"""Фикстуры API-тестов: настоящая тестовая БД Postgres с откатом транзакции после каждого теста.

Тесты выполняются на **Postgres**, а не на SQLite, чтобы поведение соответствовало
production-базе: совпадают работа с JSON и ограничения. Если тестовая база данных
недоступна, набор тестов **пропускается**, поэтому локальные запуски без БД остаются
успешными. В CI база поднимается как service container.

Изоляция: каждый тест выполняется внутри транзакции, привязанной к одному соединению,
и в конце транзакция откатывается. Режим ``join_transaction_mode="create_savepoint"``
позволяет собственным вызовам ``commit()`` внутри приложения превращаться в savepoint,
поэтому изменения не протекают между тестами.
"""

from __future__ import annotations

import os
from collections.abc import Callable, Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session

from backend.api.config import get_settings
from backend.api.db import Base
from backend.api.deps import get_db, get_token_verifier
from backend.api.main import app

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://alphawright:alphawright@localhost:5432/alphawright_test",
)


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    """Общий на сессию engine для тестовой БД; пропускает набор тестов, если БД недоступна."""
    eng = create_engine(TEST_DATABASE_URL)
    try:
        with eng.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception as exc:  # noqa: BLE001 — любая ошибка подключения означает "пропустить"
        eng.dispose()
        pytest.skip(f"test database unavailable at {TEST_DATABASE_URL}: {exc}")
    Base.metadata.drop_all(eng)
    Base.metadata.create_all(eng)
    yield eng
    Base.metadata.drop_all(eng)
    eng.dispose()


@pytest.fixture
def db_session(engine: Engine) -> Iterator[Session]:
    """Сессия внутри откатываемой транзакции для изоляции отдельного теста."""
    connection = engine.connect()
    trans = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    try:
        yield session
    finally:
        session.close()
        trans.rollback()
        connection.close()


@pytest.fixture
def settings_env(monkeypatch: pytest.MonkeyPatch) -> Iterator[Callable[..., None]]:
    """Переопределяет переменные окружения настроек для одного теста.
    Например, ``PLUGINS`` или ``REGISTRATION_OPEN``. Очищает кэшированные
    ``Settings``, чтобы следующий вызов ``get_settings()`` увидел новые значения,
    и очищает кэш еще раз при завершении фикстуры, чтобы последующие тесты снова
    использовали значения по умолчанию.
    """

    def apply(**env: str) -> None:
        for key, value in env.items():
            monkeypatch.setenv(key, value)
        get_settings.cache_clear()

    yield apply
    get_settings.cache_clear()


@pytest.fixture
def client(db_session: Session) -> Iterator[TestClient]:
    """TestClient, подключенный к тестовой сессии; после теста dependency overrides очищаются."""

    def override_get_db() -> Iterator[Session]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    # По умолчанию пропускаем реальную проверку у брокера при установке T-Invest токена
    # и не выполняем сетевых запросов. Тест, которому нужно проверить отказ,
    # переопределяет эту зависимость verifier'ом, выбрасывающим ошибку.
    app.dependency_overrides[get_token_verifier] = lambda: lambda token: None
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
