"""Предпросмотр формулы: запуск на фиксированном синтетическом примере.

Возвращаются использованные входные данные и сигнал. Проверки ``run_preview`` чистые:
без БД и сети. Проверки обработчика используют клиент и подтверждают, что для
предпросмотра нужна аутентификация, но не нужен брокерский токен.
"""

from __future__ import annotations

from fastapi.testclient import TestClient

from backend.api.services.preview import run_preview
from tests.api.util import register_and_login


def test_preview_shape_and_only_used_input() -> None:
    result = run_preview("rank(close)")
    assert len(result.timestamps) == 30
    assert result.tickers == ["AAA", "BBB", "CCC", "DDD", "EEE"]
    assert len(result.signal) == 30 and len(result.signal[0]) == 5
    assert set(result.inputs) == {"close"}
    assert len(result.inputs["close"]) == 30 and len(result.inputs["close"][0]) == 5


def test_preview_reports_derived_inputs() -> None:
    result = run_preview("returns - adv20")
    assert set(result.inputs) == {"returns", "adv20"}


def test_preview_excludes_indclass_selector() -> None:
    result = run_preview("indneutralize(returns, IndClass.sector)")
    assert set(result.inputs) == {"returns"}  # селектор группировки не является входной таблицей


def test_preview_returns_sectors_only_when_grouping_used() -> None:
    grouped = run_preview("indneutralize(returns, IndClass.sector)")
    assert grouped.sectors == ["energy", "energy", "energy", "financial", "financial"]
    # Без секторной группировки секторы не возвращаются, поэтому легенда редактора скрыта.
    assert run_preview("rank(close)").sectors is None


def test_preview_scalar_broadcasts_with_no_inputs() -> None:
    result = run_preview("1")
    assert len(result.signal) == 30 and len(result.signal[0]) == 5
    assert result.inputs == {}


def test_preview_sample_is_non_degenerate() -> None:
    # rank по полностью заполненному close дает конечное значение в каждой ячейке:
    # это защищает от полностью NaN-примера.
    result = run_preview("rank(close)")
    assert all(v is not None for row in result.signal for v in row)


def test_preview_intraday_formula_is_not_constant() -> None:
    # Проверяет независимые спреды O/H/L: при фиксированных отношениях результат был бы константой.
    result = run_preview("(close - open) / ((high - low) + .001)")
    values = [v for row in result.signal for v in row if v is not None]
    assert len(values) > 1 and max(values) != min(values)


def test_preview_endpoint_requires_auth(client: TestClient) -> None:
    assert client.post("/api/dsl/preview", json={"formula": "rank(close)"}).status_code == 401


def test_preview_endpoint_works_without_broker_token(client: TestClient) -> None:
    headers = register_and_login(client, "preview@example.com")  # токен намеренно не задается
    resp = client.post("/api/dsl/preview", json={"formula": "rank(close)"}, headers=headers)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert len(body["timestamps"]) == 30
    assert set(body["inputs"]) == {"close"}
    assert len(body["signal"]) == 30 and len(body["signal"][0]) == 5


def test_preview_endpoint_bad_formula_is_422(client: TestClient) -> None:
    headers = register_and_login(client, "previewbad@example.com")
    resp = client.post("/api/dsl/preview", json={"formula": "rank("}, headers=headers)
    assert resp.status_code == 422
