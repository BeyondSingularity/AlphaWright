"""Пресеты наборов инструментов, из которых пользователь выбирает область расчёта.

Данные доступны только для чтения и не требуют аутентификации: пресеты являются
статической публичной справочной информацией, которая используется интерфейсом
для выбора набора инструментов.

Полный каталог инструментов MOEX с возможностью просмотра и отбора для
пользовательских наборов отложен до Phase 7. При этом пользовательские списки
тикеров уже поддерживаются при запуске бэктеста: они разрешаются на уровне
загрузки рыночных данных.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, status

from backend.api.schemas.instruments import UniverseOut
from backend.data.universe import PRESETS

router = APIRouter(prefix="/instruments", tags=["instruments"])


@router.get("/universes", response_model=list[UniverseOut])
def list_universes() -> list[UniverseOut]:
    """All universe presets and the tickers they resolve to."""
    return [UniverseOut(name=name, tickers=list(tickers)) for name, tickers in PRESETS.items()]


@router.get("/universes/{name}", response_model=UniverseOut)
def get_universe(name: str) -> UniverseOut:
    """One universe preset by name."""
    if name not in PRESETS:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Unknown universe preset {name!r}")
    return UniverseOut(name=name, tickers=list(PRESETS[name]))
