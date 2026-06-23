"""Запуск и просмотр бэктестов.

Запуск выполняется синхронно: в рамках одного запроса формула компилируется,
рыночные данные загружаются, формула вычисляется, затем выполняется бэктест и
результат сохраняется в базе данных. Если данные уже есть в кеше, они берутся
оттуда; при первом запросе к пользовательскому набору инструментов данные могут
загружаться по сети.

Очередь задач здесь не используется. Запуск реализован обычной функцией, поэтому
при необходимости её можно будет обернуть очередью позже без изменения этого кода.

Для одной записи используются два представления: список и создание возвращают
краткий ``BacktestSummary``, а эндпоинт детального просмотра возвращает
``BacktestDetail`` с полной дневной историей.

"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy import select

from backend.api.deps import CurrentUser, DbSession, LlmClientDep, MarketLoader, PluginScope
from backend.api.models.alpha import Alpha
from backend.api.models.backtest import Backtest
from backend.api.models.user import User
from backend.api.schemas.backtest import BacktestDetail, BacktestRequest, BacktestSummary
from backend.api.schemas.llm import SummaryResult
from backend.api.services.backtest_runner import run_user_backtest
from backend.llm.summaries import summarize_metrics

router = APIRouter(prefix="/backtests", tags=["backtests"])


@router.post("", response_model=BacktestSummary, status_code=status.HTTP_201_CREATED)
def run(
    req: BacktestRequest,
    user: CurrentUser,
    db: DbSession,
    loader: MarketLoader,
    scope: PluginScope,
) -> Backtest:
    """Запускает и сохраняет бэктест по ``alpha_id`` или разовой ``formula``."""
    name: str | None
    if req.alpha_id is not None:
        alpha = db.get(Alpha, req.alpha_id)
        if alpha is None or alpha.user_id != user.id:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Alpha not found")
        formula = alpha.formula
        name = req.name or alpha.name
    else:
        assert req.formula is not None  # Гарантировано валидацией BacktestRequest
        formula = req.formula
        name = req.name

    result = run_user_backtest(loader, formula, req.universe, req.start, req.end, req.params, scope)
    backtest = Backtest(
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
    db.add(backtest)
    db.commit()
    db.refresh(backtest)
    return backtest


@router.get("", response_model=list[BacktestSummary])
def list_backtests(user: CurrentUser, db: DbSession) -> list[Backtest]:
    """Возвращает бэктесты текущего пользователя в кратком виде, начиная с самых новых."""
    rows = db.scalars(
        select(Backtest).where(Backtest.user_id == user.id).order_by(Backtest.created_at.desc())
    )
    return list(rows)


@router.get("/{backtest_id}", response_model=BacktestDetail)
def get_backtest(backtest_id: int, user: CurrentUser, db: DbSession) -> Backtest:
    """Возвращает один из бэктестов текущего пользователя с полной историей дня."""
    return _owned(db, user, backtest_id)


@router.post("/{backtest_id}/summary", response_model=SummaryResult)
def generate_backtest_summary(
    backtest_id: int,
    user: CurrentUser,
    db: DbSession,
    client: LlmClientDep,
    lang: Literal["ru", "en"] = "ru",
) -> SummaryResult:
    """Создаёт или обновляет текстовое описание метрик для выбранного языка.

    Используется явный ``POST``: обычный ``GET`` никогда не вызывает LLM.
    Исходные метрики остаются основным источником данных; это поясняющее описание,
    а не инвестиционная рекомендация.
    """
    backtest = _owned(db, user, backtest_id)
    text = summarize_metrics(client, backtest.metrics, lang, kind="backtest")
    backtest.ai_summary = {**backtest.ai_summary, lang: text}
    db.commit()
    return SummaryResult(lang=lang, summary=text)


@router.delete("/{backtest_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_backtest(backtest_id: int, user: CurrentUser, db: DbSession) -> Response:
    """Удаляет один из бэктестов текущего пользователя."""
    db.delete(_owned(db, user, backtest_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _owned(db: DbSession, user: User, backtest_id: int) -> Backtest:
    """Возвращает бэктест, принадлежащий ``user``, или ``404``.

    Возвращается именно ``404``, а не ``403``, чтобы не раскрывать существование
    записей других пользователей.
    """
    backtest = db.get(Backtest, backtest_id)
    if backtest is None or backtest.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Backtest not found")
    return backtest
