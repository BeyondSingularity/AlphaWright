"""Публичный эндпоинт с возможностями сервера.

Эндпоинт доступен только для чтения и не требует аутентификации: странице входа
и регистрации нужно знать значение ``registration_open`` ещё до входа пользователя,
а уровень плагинов и флаг LLM влияют на отображение интерфейса.

Эти данные не являются чувствительными. На сервере с уровнем плагинов,
разрешающим выполнение кода, регистрация всегда закрыта, поэтому раскрытие уровня
плагинов не даёт возможности для эксплуатации. Это единая точка, через которую
frontend читает конфигурацию сервера; она заменяет старый эндпоинт ``/llm/status``.
"""

from __future__ import annotations

from fastapi import APIRouter

from backend.api.config import get_settings
from backend.api.deps import LlmClientDep
from backend.api.schemas.meta import MetaOut

router = APIRouter(tags=["meta"])


@router.get("/meta", response_model=MetaOut)
def get_meta(client: LlmClientDep) -> MetaOut:
    settings = get_settings()
    return MetaOut(
        registration_open=settings.registration_open,
        plugins_tier=settings.plugins,
        llm_enabled=client.configured,
    )
