"""Таблица ``users``: учётные данные пользователя и зашифрованный токен брокера.

Пользователю принадлежат альфы, результаты бэктестов и библиотеки плагинов.
Поле ``username`` используется как публичное имя пользователя и входит в имена
его библиотек в DSL, например ``alice::indicators::rsi``. Поэтому оно должно
иметь формат идентификатора и быть уникальным. Поле ``email`` используется
для входа в систему.

Токен T-Invest является восстанавливаемым секретом: сервис должен расшифровать
его, чтобы запрашивать рыночные данные от имени пользователя. Поэтому токен
хранится в поле ``tinvest_token_encrypted`` в зашифрованном виде с использованием
Fernet, а не в виде хеша. Поле может быть пустым, пока пользователь не добавит
токен. Пароль, напротив, хранится только как односторонний хеш в
``hashed_password`` и не может быть восстановлен.

Для live forward-test дополнительно нужен отдельный sandbox-токен. Токен только
для чтения рыночных данных не может размещать заявки, а sandbox-токен не подходит
для обычных методов получения рыночных данных, поэтому эти токены разделены.
``sandbox_token_encrypted`` хранится так же: в зашифрованном виде с Fernet и
может быть пустым, пока пользователь не добавит sandbox-токен.

``disabled`` — флаг мягкого отключения учётной записи, который устанавливается
через операторский CLI. Отключённый пользователь не может пройти аутентификацию,
но его записи в базе данных, включая библиотеки, от которых могут зависеть
другие пользователи, сохраняются.

"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from backend.api.db import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    hashed_password: Mapped[str] = mapped_column(String)
    tinvest_token_encrypted: Mapped[str | None] = mapped_column(String, default=None)
    sandbox_token_encrypted: Mapped[str | None] = mapped_column(String, default=None)
    disabled: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
