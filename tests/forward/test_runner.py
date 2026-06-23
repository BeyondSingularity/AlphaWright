"""Unit-тесты runner forward-тестов: фильтр торгового дня, запись результата и изоляция ошибок.

БД и дневной шаг заменены заглушками. Эти тесты проверяют собственное поведение
runner: пропуск неторгового дня, запись истории, обновление ``last_execution_date``
и продолжение пакета после сбоя одного теста.
"""

from __future__ import annotations

from datetime import date
from types import SimpleNamespace
from typing import Any

import pytest

import backend.forward.runner as runner_mod
from backend.forward.live import StepSnapshot
from backend.forward.runner import run_due_forward_tests

_TODAY = date(2024, 1, 10)


class _FakeDb:
    def __init__(self, tests: list[Any]) -> None:
        self._tests = tests
        self.added: list[Any] = []
        self.commits = 0
        self.rollbacks = 0

    def execute(self, _stmt: object) -> SimpleNamespace:
        return SimpleNamespace(scalars=lambda: SimpleNamespace(all=lambda: self._tests))

    def add(self, obj: Any) -> None:
        self.added.append(obj)

    def commit(self) -> None:
        self.commits += 1

    def rollback(self) -> None:
        self.rollbacks += 1


def _test_row(test_id: int) -> SimpleNamespace:
    return SimpleNamespace(
        id=test_id,
        user_id=1,
        formula="close",
        universe=["SBER"],
        params={"aggressiveness": 1.0, "cap": None},
        sandbox_account_id="acc",
        last_execution_date=None,
    )


def _schedule(*, open_: bool) -> SimpleNamespace:
    return SimpleNamespace(is_trading_day=lambda _day: open_)


def _ok_step(*_args: object, **_kwargs: object) -> StepSnapshot:
    return StepSnapshot(
        portfolio_value=999.0, positions={"SBER": {"lots": 1, "value": 100.0}}, orders={"SBER": 1}
    )


def test_gate_closed_runs_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(runner_mod, "execute_forward_step", _ok_step)
    db = _FakeDb([_test_row(1)])
    outcomes = run_due_forward_tests(
        db,  # type: ignore[arg-type]
        today=_TODAY,
        schedule=_schedule(open_=False),  # type: ignore[arg-type]
        build_clients=lambda _t: (None, None),  # type: ignore[arg-type,return-value]
    )
    assert outcomes == []
    assert db.added == [] and db.commits == 0


def test_open_day_executes_and_advances_each_test(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(runner_mod, "execute_forward_step", _ok_step)
    tests = [_test_row(1), _test_row(2)]
    db = _FakeDb(tests)
    outcomes = run_due_forward_tests(
        db,  # type: ignore[arg-type]
        today=_TODAY,
        schedule=_schedule(open_=True),  # type: ignore[arg-type]
        build_clients=lambda _t: (None, None),  # type: ignore[arg-type,return-value]
    )
    assert [o.status for o in outcomes] == ["ok", "ok"]
    assert len(db.added) == 2 and db.commits == 2
    assert all(t.last_execution_date == _TODAY for t in tests)


def test_one_failure_does_not_stop_the_batch(monkeypatch: pytest.MonkeyPatch) -> None:
    def flaky(*_args: object, **kwargs: object) -> StepSnapshot:
        if kwargs["account_id"] == "boom":
            raise RuntimeError("broker exploded")
        return _ok_step()

    monkeypatch.setattr(runner_mod, "execute_forward_step", flaky)
    good, bad = _test_row(1), _test_row(2)
    bad.sandbox_account_id = "boom"
    db = _FakeDb([bad, good])
    outcomes = run_due_forward_tests(
        db,  # type: ignore[arg-type]
        today=_TODAY,
        schedule=_schedule(open_=True),  # type: ignore[arg-type]
        build_clients=lambda _t: (None, None),  # type: ignore[arg-type,return-value]
    )
    statuses = {o.test_id: o.status for o in outcomes}
    assert statuses == {2: "error", 1: "ok"}
    assert db.rollbacks == 1 and db.commits == 1
    assert good.last_execution_date == _TODAY and bad.last_execution_date is None
