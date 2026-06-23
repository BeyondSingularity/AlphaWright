"""ORM-модели приложения.

При импорте этого пакета все таблицы регистрируются в ``Base.metadata``.
Благодаря этому Alembic autogenerate и ``create_all`` видят полную схему базы данных.

"""

from __future__ import annotations

from backend.api.models.alpha import Alpha
from backend.api.models.backtest import Backtest
from backend.api.models.forward import ForwardTest, ForwardTestHistory
from backend.api.models.library import Library
from backend.api.models.replay import Replay
from backend.api.models.user import User

__all__ = [
    "Alpha",
    "Backtest",
    "ForwardTest",
    "ForwardTestHistory",
    "Library",
    "Replay",
    "User",
]
