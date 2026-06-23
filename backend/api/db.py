"""SQLAlchemy engine, фабрика сессий и декларативная база моделей.

Во всем API используется синхронный режим синхронный engine и Session, соответствующие синхронному
вычислительному ядру. FastAPI выполняет наши синхронные route handlers в threadpool,
поэтому event loop при этом не блокируется.

Engine создается из настроек при импорте модуля, но подключается к базе лениво:
сам импорт приложения не обращается к базе данных. В тестах зависимость ``get_db``
переопределяется собственным engine, поэтому production URL здесь не используется.
"""

from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from backend.api.config import get_settings

engine = create_engine(get_settings().database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    """Декларативная база для всех ORM-моделей с общими метаданными."""
