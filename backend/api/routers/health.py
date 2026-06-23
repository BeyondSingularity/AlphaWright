"""Проверка доступности сервиса."""

from __future__ import annotations

from fastapi import APIRouter

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict[str, str]:
    """Возвращает 200, если сервис запущен; используется docker-compose и health-check-проверками"""
    return {"status": "ok"}
