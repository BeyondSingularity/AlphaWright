"""Запуск и просмотр replay по схеме бэктеста: выполнить, сохранить и вернуть результат.

Replay ограничен по периоду и выполняется синхронно, как бэктест. Поэтому процесс
имеет ту же форму: запрос компилирует формулу, загружает данные для принятия
решений и архивные цены на 10:05, выполняет дискретный replay, сохраняет запись
в базе данных и только после этого возвращает ответ.

Для одной записи используются два представления: список и создание возвращают
краткий ``ReplaySummary``, а эндпоинт детального просмотра возвращает
``ReplayDetail`` с полной дневной историей.
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy import select

from backend.api.deps import (
    CurrentUser,
    DbSession,
    LlmClientDep,
    MarketLoader,
    MinuteArchiveDep,
    PluginScope,
)
from backend.api.models.alpha import Alpha
from backend.api.models.replay import Replay
from backend.api.models.user import User
from backend.api.schemas.llm import SummaryResult
from backend.api.schemas.replay import ReplayDetail, ReplayRequest, ReplaySummary
from backend.api.services.replay_runner import run_user_replay
from backend.api.services.shortable import resolve_tradeable
from backend.llm.summaries import summarize_metrics

router = APIRouter(prefix="/replays", tags=["replays"])


@router.post("", response_model=ReplaySummary, status_code=status.HTTP_201_CREATED)
def run(
    req: ReplayRequest,
    user: CurrentUser,
    db: DbSession,
    loader: MarketLoader,
    archive: MinuteArchiveDep,
    scope: PluginScope,
) -> Replay:
    """Запускает и сохраняет replay по ``alpha_id`` или разовой ``formula``."""
    name: str | None
    if req.alpha_id is not None:
        alpha = db.get(Alpha, req.alpha_id)
        if alpha is None or alpha.user_id != user.id:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Alpha not found")
        formula = alpha.formula
        name = req.name or alpha.name
    else:
        assert req.formula is not None  # Наличие формулы уже проверено в ReplayRequest.
        formula = req.formula
        name = req.name

    resolve_tradeable(
        loader, req.universe
    )  # Проверяем только пользовательский список: инструменты должны быть доступны для шорта.
    result = run_user_replay(
        loader, archive, formula, req.universe, req.start, req.end, req.params, scope
    )
    replay = Replay(
        user_id=user.id,
        alpha_id=req.alpha_id,
        name=name,
        formula=formula,
        universe=req.universe,
        period_start=req.start,
        period_end=req.end,
        params=req.params.model_dump(),
        metrics=result.metrics,
        history=result.history,
    )
    db.add(replay)
    db.commit()
    db.refresh(replay)
    return replay


@router.get("", response_model=list[ReplaySummary])
def list_replays(user: CurrentUser, db: DbSession) -> list[Replay]:
    """Возвращает replay-запуски текущего пользователя в кратком виде, начиная с самых новых."""
    rows = db.scalars(
        select(Replay).where(Replay.user_id == user.id).order_by(Replay.created_at.desc())
    )
    return list(rows)


@router.get("/{replay_id}", response_model=ReplayDetail)
def get_replay(replay_id: int, user: CurrentUser, db: DbSession) -> Replay:
    """Возвращает один replay-запуск текущего пользователя с полной дневной историей."""
    return _owned(db, user, replay_id)


@router.post("/{replay_id}/summary", response_model=SummaryResult)
def generate_replay_summary(
    replay_id: int,
    user: CurrentUser,
    db: DbSession,
    client: LlmClientDep,
    lang: Literal["ru", "en"] = "ru",
) -> SummaryResult:
    """Создаёт или обновляет текстовое описание метрик replay для выбранного языка.

    Описание устроено аналогично описанию бэктеста, потому что replay возвращает
    тот же набор метрик, но подаётся как более реалистичный этап проверки стратегии.
    Используется явный ``POST``: обычный ``GET`` никогда не вызывает LLM.
    Исходные метрики остаются основным источником данных; это поясняющее описание,
    а не инвестиционная рекомендация.
    """
    replay = _owned(db, user, replay_id)
    text = summarize_metrics(client, replay.metrics, lang, kind="replay")
    replay.ai_summary = {**replay.ai_summary, lang: text}
    db.commit()
    return SummaryResult(lang=lang, summary=text)


@router.delete("/{replay_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_replay(replay_id: int, user: CurrentUser, db: DbSession) -> Response:
    """Удаляет один replay-запуск текущего пользователя."""
    db.delete(_owned(db, user, replay_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _owned(db: DbSession, user: User, replay_id: int) -> Replay:
    """Возвращает replay-запуск, принадлежащий ``user``, или ``404``."""
    replay = db.get(Replay, replay_id)
    if replay is None or replay.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Replay not found")
    return replay
