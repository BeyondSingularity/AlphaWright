"""Endpoint словаря DSL: публичные справочные данные для редактора.

Используется для подсветки синтаксиса, автодополнения и всплывающей документации.
Аутентификация не требуется, как и для пресетов вселенной инструментов.
"""

from __future__ import annotations

from fastapi.testclient import TestClient

from backend.dsl.signatures import INPUTS, OPERATORS


def test_vocabulary_is_public_and_complete(client: TestClient) -> None:
    resp = client.get("/api/dsl/vocabulary")  # no auth header
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert {op["name"] for op in body["operators"]} == set(OPERATORS)
    assert {inp["name"] for inp in body["inputs"]} == set(INPUTS)
    assert body["indclass_levels"] == ["sector", "industry", "subindustry"]
    assert {sf["form"] for sf in body["special_forms"]} == {"advN", "IndClass.<level>"}


def test_vocabulary_entries_carry_signature_and_both_locales(client: TestClient) -> None:
    body = client.get("/api/dsl/vocabulary").json()
    delay = next(op for op in body["operators"] if op["name"] == "delay")
    assert delay["arity"] == "2"
    assert delay["signature"] == "delay(Field, Scalar) → Field<Number>"
    assert delay["meaning"]["ru"] and delay["meaning"]["en"]
    assert delay["example"] == "delay(close, 5)"
