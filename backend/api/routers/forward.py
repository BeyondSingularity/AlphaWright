"""Запуск, приостановка, возобновление и просмотр live forward-тестов.

В отличие от встроенного бэктеста или replay, forward-тест является долговременным
и продолжающимся процессом. При запуске открывается sandbox-счёт и сохраняется
запись в базе данных, после чего cron-задача выполняет тест ежедневно.
Приостановка прекращает ежедневное выполнение, но сохраняет счёт и позиции для
последующего возобновления. Для чтения доступны текущий статус ``ForwardSummary``
и история отдельных выполнений ``ForwardHistoryPoint``
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy import select
from t_tech.invest import RequestError

from backend.api.deps import CurrentUser, DbSession, MarketLoader, SandboxDep
from backend.api.models.forward import ForwardTest, ForwardTestHistory
from backend.api.models.user import User
from backend.api.schemas.forward import ForwardHistoryPoint, ForwardStartRequest, ForwardSummary
from backend.api.services.forward_service import start_forward_test

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/forward", tags=["forward"])


@router.post("", response_model=ForwardSummary, status_code=status.HTTP_201_CREATED)
def start(
    req: ForwardStartRequest,
    user: CurrentUser,
    db: DbSession,
    loader: MarketLoader,
    sandbox: SandboxDep,
) -> ForwardTest:
    """Запускает forward-тест: открывает и пополняет sandbox-счёт, фиксирует набор инструментов"""
    return start_forward_test(db, user, req, loader=loader, sandbox=sandbox)


@router.post("/{test_id}/stop", response_model=ForwardSummary)
def stop(test_id: int, user: CurrentUser, db: DbSession) -> ForwardTest:
    """Приостанавливает forward-тест.
    Ежедневное выполнение прекращается, но sandbox-счёт и позиции сохраняются,
    чтобы тест можно было возобновить.
    """
    test = _owned(db, user, test_id)
    test.is_running = False
    db.commit()
    db.refresh(test)
    return test


@router.post("/{test_id}/resume", response_model=ForwardSummary)
def resume(test_id: int, user: CurrentUser, db: DbSession) -> ForwardTest:
    """Возобновляет приостановленный forward-тест.
    В следующий торговый день ребалансировка начнётся с уже удерживаемых позиций.
    """
    test = _owned(db, user, test_id)
    test.is_running = True
    db.commit()
    db.refresh(test)
    return test


@router.get("", response_model=list[ForwardSummary])
def list_forward(user: CurrentUser, db: DbSession) -> list[ForwardTest]:
    """Возвращает forward-тесты текущего пользователя, начиная с самых новых."""
    rows = db.scalars(
        select(ForwardTest)
        .where(ForwardTest.user_id == user.id)
        .order_by(ForwardTest.created_at.desc())
    )
    return list(rows)


@router.get("/{test_id}", response_model=ForwardSummary)
def get_forward(test_id: int, user: CurrentUser, db: DbSession) -> ForwardTest:
    """Возвращает статус одного из forward-тестов текущего пользователя."""
    return _owned(db, user, test_id)


@router.get("/{test_id}/history", response_model=list[ForwardHistoryPoint])
def history(test_id: int, user: CurrentUser, db: DbSession) -> list[ForwardTestHistory]:
    """Возвращает историю выполнений: стоимость портфеля и позиции во времени, начиная с ранних"""
    _owned(db, user, test_id)
    rows = db.scalars(
        select(ForwardTestHistory)
        .where(ForwardTestHistory.test_id == test_id)
        .order_by(ForwardTestHistory.executed_at)
    )
    return list(rows)


@router.delete("/{test_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_forward(test_id: int, user: CurrentUser, db: DbSession, sandbox: SandboxDep) -> Response:
    """Удаляет forward-тест и закрывает связанный с ним sandbox-счёт."""
    test = _owned(db, user, test_id)
    try:
        sandbox.close_account(test.sandbox_account_id)
    except RequestError:  # Аккаунт уже закрыт или недоступен
        logger.warning("could not close sandbox account %s", test.sandbox_account_id)
    db.delete(test)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _owned(db: DbSession, user: User, test_id: int) -> ForwardTest:
    """Возвращает forward-тест, принадлежащий ``user``, или ``404``.
    Возвращается именно ``404``, а не ``403``, чтобы не раскрывать существование
    записей других пользователей.
    """
    test = db.get(ForwardTest, test_id)
    if test is None or test.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Forward-test not found")
    return test
