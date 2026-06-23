"""Запуск forward-test: валидация, фиксация universe, открытие и пополнение sandbox-счета.

Остальные переходы состояния проще и находятся в router: *pause* и *resume*
только изменяют ``is_running``. Счет и позиции при этом сохраняются, поэтому
приостановленный тест можно продолжить. *delete* закрывает счет. Ежедневное
исполнение относится к задаче cron runner (:mod:`backend.forward.runner`).

Порядок запуска следующий: сначала проверяется, что формула компилируется
(чтобы некорректная формула была отклонена до открытия счета), затем universe
фиксируется как конкретный список тикеров. Для пользовательского списка сразу
проверяется доступность инструментов для торговли; preset-наборы фиксируются
целиком, а недоступные короткие позиции пропускаются уже на этапе исполнения.
После этого открывается и пополняется новый sandbox-счет, затем сохраняется
постоянная запись.
"""

from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from backend.api.models.alpha import Alpha
from backend.api.models.forward import ForwardTest
from backend.api.models.user import User
from backend.api.schemas.forward import ForwardStartRequest
from backend.api.services.shortable import resolve_tradeable
from backend.data.market_data import MarketDataLoader
from backend.data.tinvest.sandbox import SandboxClient
from backend.dsl import compile_formula


def start_forward_test(
    db: Session,
    user: User,
    req: ForwardStartRequest,
    *,
    loader: MarketDataLoader,
    sandbox: SandboxClient,
) -> ForwardTest:
    """Проверяет формулу и universe, открывает и пополняет счет, затем сохраняет тест."""
    name: str | None
    if req.alpha_id is not None:
        alpha = db.get(Alpha, req.alpha_id)
        if alpha is None or alpha.user_id != user.id:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Alpha not found")
        formula = alpha.formula
        name = req.name or alpha.name
    else:
        assert req.formula is not None  # Гарантируется валидацией ForwardStartRequest
        formula = req.formula
        name = req.name

    compile_formula(formula)

    infos = resolve_tradeable(loader, req.universe)

    account_id = sandbox.open_account(name=name or "forward-test")
    sandbox.pay_in(account_id, req.params.capital)

    test = ForwardTest(
        user_id=user.id,
        alpha_id=req.alpha_id,
        name=name,
        formula=formula,
        universe=[info.ticker for info in infos],
        params=req.params.model_dump(),
        sandbox_account_id=account_id,
        is_running=True,
    )
    db.add(test)
    db.commit()
    db.refresh(test)
    return test
