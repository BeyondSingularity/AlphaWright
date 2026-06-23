"""Runner forward-test: идемпотентный пакетный процесс, управляемый состоянием в БД.

Процесс вызывается cron-расписанием каждое торговое утро: в 10:05 и в несколько
дополнительных моментов для повторной попытки. Сам runner не хранит внутреннего
состояния. При каждом запуске он получает из БД источник истины: список активных
forward-test и значение ``last_execution_date`` для каждого из них.

Проверка ``last_execution_date`` делает повторные вызовы безопасными: тест,
который уже был выполнен сегодня, не будет выбран повторно. Вместе с механизмом
самовосстановления в шаге исполнения, который торгует только отклонение от целевого
портфеля, это обеспечивает устойчивость forward-test к перезапускам backend.

Проверка торгового дня и создание брокерских клиентов пользователя передаются как
зависимости. Это позволяет покрывать runner модульными тестами с поддельными
реализациями, а в CLI-команде `run-forward` использовать реальные клиенты.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from backend.api.models.forward import ForwardTest, ForwardTestHistory
from backend.data.market_data import MarketDataLoader
from backend.data.tinvest.sandbox import SandboxClient
from backend.data.tinvest.schedule import ScheduleClient
from backend.forward.live import execute_forward_step

logger = logging.getLogger(__name__)

#: Создает для теста два брокерских клиента: загрузчик рыночных данных и
# sandbox-клиент, используя токены пользователя.
ClientBuilder = Callable[[ForwardTest], tuple[MarketDataLoader, SandboxClient]]


@dataclass(frozen=True)
class RunOutcome:
    """Результат обработки одного forward-test в текущем запуске."""

    test_id: int
    status: str  # "ok" | "error"
    detail: str = ""


def run_due_forward_tests(
    db: Session, *, today: date, schedule: ScheduleClient, build_clients: ClientBuilder
) -> list[RunOutcome]:
    """Запустить все активные тесты, еще не выполненные сегодня, если MOEX открыт.

    Функция идемпотентна: проверка ``last_execution_date < today`` делает безопасными
    перезапуск backend, пропущенный запуск cron и повторный вызов. Тест, уже выполненный
    сегодня, просто не попадет в выборку.
    """
    if today.weekday() >= 5:
        logger.info("%s is a weekend; forward-tests run weekday sessions only", today)
        return []
    if not schedule.is_trading_day(today):
        logger.info("MOEX is closed on %s; no forward-tests run", today)
        return []
    stmt = select(ForwardTest).where(
        ForwardTest.is_running.is_(True),
        or_(
            ForwardTest.last_execution_date.is_(None),
            ForwardTest.last_execution_date < today,
        ),
    )
    return [
        _run_one(db, test, today=today, build_clients=build_clients)
        for test in db.execute(stmt).scalars().all()
    ]


def _run_one(
    db: Session, test: ForwardTest, *, today: date, build_clients: ClientBuilder
) -> RunOutcome:
    try:
        loader, sandbox = build_clients(test)
        params = test.params
        snapshot = execute_forward_step(
            test.formula,
            test.universe,
            loader=loader,
            sandbox=sandbox,
            account_id=test.sandbox_account_id,
            today=today,
            aggressiveness=float(params["aggressiveness"]),
            cap=params.get("cap"),
        )
        db.add(
            ForwardTestHistory(
                test_id=test.id,
                portfolio_value=snapshot.portfolio_value,
                positions=snapshot.positions,
            )
        )
        test.last_execution_date = today
        db.commit()
        return RunOutcome(test.id, "ok")
    except Exception as exc:  # noqa: BLE001 — сбой одного теста не должен останавливать весь пакет
        db.rollback()
        logger.exception("forward-test %s failed", test.id)
        return RunOutcome(test.id, "error", str(exc))
