"""Схема ответа для публичной проверки возможностей сервера."""

from __future__ import annotations

from pydantic import BaseModel

from backend.plugins.tiers import PluginTier


class MetaOut(BaseModel):
    """Сведения уровня сервера, необходимые фронтенду для настройки интерфейса.

    Публичные данные, доступные до входа в систему: ``registration_open``
    (показывать или скрывать форму регистрации), ``plugins_tier`` (какие типы
    библиотек разрешено загружать, если такая возможность есть) и ``llm_enabled``
    (показывать ли функции ИИ). Эти сведения не являются конфиденциальными.
    """

    registration_open: bool
    plugins_tier: PluginTier
    llm_enabled: bool
