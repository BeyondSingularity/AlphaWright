"""Ключевой тест устойчивости: runner идемпотентен и корректно переживает перезапуск.

Тест выполняется на настоящей тестовой БД, потому что условие
``last_execution_date < today`` находится в SQL. Дневной шаг заменяется заглушкой,
а торговое расписание принудительно считается открытым. Устойчивость к перезапуску
проверяется именно так: runner не хранит состояние в памяти, поэтому при повторном
вызове, имитирующем перезапуск, он заново читает БД и ведет себя корректно — не
запускает повторно тесты, уже выполненные сегодня, и продолжает выполнение на
следующий день.
"""

from __future__ import annotations

from datetime import date
from types import SimpleNamespace
from typing import cast

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

import backend.forward.runner as runner_mod
from backend.api.models.forward import ForwardTest, ForwardTestHistory
from backend.api.models.user import User
from backend.data.tinvest.schedule import ScheduleClient
from backend.forward.live import StepSnapshot
from backend.forward.runner import ClientBuilder, run_due_forward_tests

_OPEN = cast(ScheduleClient, SimpleNamespace(is_trading_day=lambda _day: True))
_NO_CLIENTS = cast(ClientBuilder, lambda _test: (None, None))  # дневной шаг заменен заглушкой


def _history_count(db: Session, test_id: int) -> int:
    stmt = (
        select(func.count())
        .select_from(ForwardTestHistory)
        .where(ForwardTestHistory.test_id == test_id)
    )
    return db.scalar(stmt) or 0


def test_runner_idempotent_and_resumes_next_day(
    db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = User(username="fwd", email="fwd@example.com", hashed_password="x")
    db_session.add(user)
    db_session.flush()
    test = ForwardTest(
        user_id=user.id,
        formula="close",
        universe=["SBER"],
        params={"aggressiveness": 1.0, "cap": None},
        sandbox_account_id="acc",
        is_running=True,
    )
    db_session.add(test)
    db_session.commit()

    monkeypatch.setattr(
        runner_mod,
        "execute_forward_step",
        lambda *a, **k: StepSnapshot(
            portfolio_value=1000.0, positions={"SBER": {"lots": 1, "value": 100.0}}, orders={}
        ),
    )

    day1 = date(2024, 1, 10)
    out1 = run_due_forward_tests(db_session, today=day1, schedule=_OPEN, build_clients=_NO_CLIENTS)
    assert [o.status for o in out1] == ["ok"]
    db_session.refresh(test)
    assert test.last_execution_date == day1
    assert _history_count(db_session, test.id) == 1

    # "Перезапуск": повторный вызов в тот же день.
    # Тест уже выполнен, поэтому ничего не запускается повторно.
    out2 = run_due_forward_tests(db_session, today=day1, schedule=_OPEN, build_clients=_NO_CLIENTS)
    assert out2 == []
    assert _history_count(db_session, test.id) == 1

    # На следующий торговый день выполнение продолжается.
    out3 = run_due_forward_tests(
        db_session, today=date(2024, 1, 11), schedule=_OPEN, build_clients=_NO_CLIENTS
    )
    assert [o.status for o in out3] == ["ok"]
    assert _history_count(db_session, test.id) == 2


def test_runner_skips_when_market_closed(db_session: Session) -> None:
    closed = cast(ScheduleClient, SimpleNamespace(is_trading_day=lambda _day: False))
    out = run_due_forward_tests(
        db_session, today=date(2024, 1, 1), schedule=closed, build_clients=_NO_CLIENTS
    )
    assert out == []
