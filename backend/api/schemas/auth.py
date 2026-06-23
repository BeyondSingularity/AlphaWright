"""Модели данных для запросов и ответов, связанных с аутентификацией и учетной записью."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

#: Имя пользователя используется как часть пространства имен DSL,
# например ``alice::lib::op``, поэтому оно должно быть корректным идентификатором.
_USERNAME = r"^[a-zA-Z_]\w*$"


class UserCreate(BaseModel):
    """Данные для регистрации пользователя."""

    username: str = Field(min_length=1, max_length=64, pattern=_USERNAME)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

    @field_validator("username")
    @classmethod
    def _lower(cls, value: str) -> str:
        return value.lower()


class UserOut(BaseModel):
    """Представление пользователя в ответах API; хеш пароля и токен не возвращаются."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: EmailStr
    created_at: datetime
    has_tinvest_token: bool
    has_sandbox_token: bool


class Token(BaseModel):
    """Токен доступа, возвращаемый при успешной аутентификации."""

    access_token: str
    token_type: str = "bearer"


class TinvestTokenIn(BaseModel):
    """Схема запроса для сохранения или обновления пользовательского API-токена T-Invest."""

    token: str = Field(min_length=1)


class SandboxTokenIn(BaseModel):
    """Схема запроса для сохранения или обновления sandbox-токена T-Invest пользователя.

    Этот токен хранится отдельно от токена для чтения рыночных данных: live forward-test
    размещает заявки, поэтому ему требуется sandbox-токен. При этом sandbox-токен
    не принимается обычными методами получения рыночных данных, поэтому эти токены
    не могут совпадать.
    """

    token: str = Field(min_length=1)
