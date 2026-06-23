"""Настройки приложения, считываемые из окружения в стиле 12-factor.

Секреты: ключ подписи JWT, ключ Fernet для шифрования брокерских токенов
пользователей, а также URL базы данных берутся из переменных окружения.
В режиме разработки они загружаются из ``.env``. Значения по умолчанию здесь —
**небезопасные заглушки для разработки**: с ними приложение и тесты запускаются
без дополнительной настройки. В реальном развертывании каждое такое значение
должно быть переопределено через окружение, например через docker-compose.
Не используйте значения по умолчанию в production.

``get_settings`` кэшируется, поэтому весь процесс использует один экземпляр
``Settings``. Тесты, которым нужны другие значения, очищают кэш
(см. ``tests/api/conftest.py``).
"""

from __future__ import annotations

from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from backend.plugins.tiers import PluginTier, runs_user_code


class Settings(BaseSettings):
    """
    Конфигурация времени выполнения.
    Имена полей соответствуют env-переменным в верхнем регистре
    """

    # DEV значения, перезаписываемые через окружение
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    database_url: str = "postgresql+psycopg://alphawright:alphawright@localhost:5432/alphawright"

    jwt_secret: str = "dev-insecure-secret-change-me-in-production"  # noqa: S105 — dev placeholder
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60 * 24  # one day

    fernet_key: str = "6dZWn_FQ3z_1bRZtU5EkFBZoQegcE4KNGgWQgtwRsFI="

    plugins: PluginTier = PluginTier.ALIASES

    registration_open: bool = True

    llm_api_key: str = ""
    llm_base_url: str = "https://openrouter.ai/api/v1"
    llm_model: str = ""
    llm_translate_max_repairs: int = 2

    @model_validator(mode="after")
    def _enforce_closed_registration_for_code_tiers(self) -> Settings:
        """Инвариант безопасности: уровни, выполняющие код, требуют закрытого экземпляра.

        Включение `operators` или `data` означает, что здесь будет выполняться Python-код,
        предоставленный пользователями. Поэтому такая конфигурация несовместима с открытой
        публичной регистрацией. Проверка выполняется при создании настроек, а не во время
        обработки запроса, чтобы опасная конфигурация не могла даже запуститься.
        """
        if runs_user_code(self.plugins) and self.registration_open:
            raise ValueError(
                f"PLUGINS={self.plugins.value} runs user-supplied code and requires "
                "REGISTRATION_OPEN=false (a closed instance). Set REGISTRATION_OPEN=false "
                "and mint accounts with the operator CLI, or use PLUGINS=aliases/off."
            )
        return self


@lru_cache
def get_settings() -> Settings:
    """Глобальные настройки процесса, один раз созданные из окружения."""
    return Settings()
