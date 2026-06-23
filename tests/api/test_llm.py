"""Обработчики LLM: проверка доступности и перевод NL→DSL на границе API.

LLM-клиент внедряется через переопределение зависимости ``get_llm_client``, поэтому
тесты выполняются офлайн, без обращения к провайдеру. Они проверяют поведение на
границе API: статус доступности, успешный перевод, корректный путь "не настроено"
и ситуацию, когда запрос невозможно перевести. В последнем случае API возвращает
аккуратный ``422``, а не некорректную формулу.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import cast
from unittest.mock import Mock

from fastapi.testclient import TestClient
from openai import OpenAI

from backend.api.deps import get_llm_client, get_market_data_loader, get_minute_archive
from backend.api.main import app
from backend.llm.client import LlmClient
from tests.api.util import FakeLoader, FakeMinuteArchive, make_market_data, register_and_login

_RUN = {"universe": "top10_moex", "start": "2022-01-03", "end": "2022-01-12"}


def _response(content: str) -> SimpleNamespace:
    usage = SimpleNamespace(prompt_tokens=1, completion_tokens=1, total_tokens=2)
    message = SimpleNamespace(content=content)
    return SimpleNamespace(choices=[SimpleNamespace(message=message)], usage=usage)


def _use_client(*contents: str, configured: bool = True) -> None:
    """Подменяет зависимость LLM-клиента заглушкой; по умолчанию заглушка настроена."""
    create = Mock()
    create.side_effect = [_response(c) for c in contents] if contents else None
    fake = Mock()
    fake.chat.completions.create = create
    client = LlmClient(
        model="m" if configured else "",
        api_key="k" if configured else "",
        base_url="http://x",
        openai_client=cast(OpenAI, fake),
    )
    app.dependency_overrides[get_llm_client] = lambda: client


def test_translate_success(client: TestClient) -> None:
    headers = register_and_login(client)
    _use_client("rank(close - delay(close, 1))")
    resp = client.post(
        "/api/llm/translate", json={"prompt": "rank by 1-day change"}, headers=headers
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["dsl"] == "rank(close - delay(close, 1))"
    assert body["type"] == "Field<Number>"


def test_translate_not_configured_is_503(client: TestClient) -> None:
    headers = register_and_login(client)
    _use_client(configured=False)
    resp = client.post("/api/llm/translate", json={"prompt": "anything"}, headers=headers)
    assert resp.status_code == 503


def test_translate_unfixable_is_422(client: TestClient) -> None:
    headers = register_and_login(client)
    _use_client(
        "rank(", "still(bad", "nope("
    )  # 1 попытка + 2 исправления по умолчанию, все невалидны
    resp = client.post("/api/llm/translate", json={"prompt": "gibberish"}, headers=headers)
    assert resp.status_code == 422
    assert "last_error" in resp.json()


def test_translate_requires_auth(client: TestClient) -> None:
    _use_client("rank(close)")
    resp = client.post("/api/llm/translate", json={"prompt": "x"})
    assert resp.status_code == 401


def _create_alpha(client: TestClient, headers: dict[str, str]) -> int:
    resp = client.post(
        "/api/alphas",
        json={"name": "a", "formula": "rank(close - delay(close, 1))"},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    return int(resp.json()["id"])


def test_alpha_summary_generates_and_caches(client: TestClient) -> None:
    headers = register_and_login(client, "alphasum@example.com")
    alpha_id = _create_alpha(client, headers)
    _use_client("This strategy favours recent winners.")

    resp = client.post(f"/api/alphas/{alpha_id}/summary?lang=en", headers=headers)
    assert resp.status_code == 200, resp.text
    assert resp.json() == {"lang": "en", "summary": "This strategy favours recent winners."}

    # GET возвращает сохраненное краткое описание и не вызывает LLM.
    got = client.get(f"/api/alphas/{alpha_id}", headers=headers)
    assert got.json()["ai_summary"] == {"en": "This strategy favours recent winners."}


def test_alpha_summary_reset_when_formula_changes(client: TestClient) -> None:
    headers = register_and_login(client, "alphareset@example.com")
    alpha_id = _create_alpha(client, headers)
    _use_client("Some intent.")
    client.post(f"/api/alphas/{alpha_id}/summary?lang=ru", headers=headers)

    patched = client.patch(
        f"/api/alphas/{alpha_id}", json={"formula": "rank(volume)"}, headers=headers
    )
    assert patched.status_code == 200
    assert patched.json()["ai_summary"] == {}  # устаревшее описание очищено


def test_alpha_summary_not_configured_is_503(client: TestClient) -> None:
    headers = register_and_login(client, "alphanocfg@example.com")
    alpha_id = _create_alpha(client, headers)
    _use_client(configured=False)
    resp = client.post(f"/api/alphas/{alpha_id}/summary", headers=headers)
    assert resp.status_code == 503


def test_backtest_summary_generates_and_caches(client: TestClient) -> None:
    headers = register_and_login(client, "btsum@example.com")
    app.dependency_overrides[get_market_data_loader] = lambda: FakeLoader(make_market_data())
    created = client.post(
        "/api/backtests", json={"formula": "rank(close)", **_RUN}, headers=headers
    ).json()

    _use_client("Modest risk-adjusted returns; fees were small.")
    resp = client.post(f"/api/backtests/{created['id']}/summary?lang=ru", headers=headers)
    assert resp.status_code == 200, resp.text
    assert resp.json()["lang"] == "ru"

    detail = client.get(f"/api/backtests/{created['id']}", headers=headers).json()
    assert detail["ai_summary"] == {"ru": "Modest risk-adjusted returns; fees were small."}


def test_replay_summary_generates_and_caches(client: TestClient) -> None:
    headers = register_and_login(client, "rpsum@example.com")
    md = make_market_data()
    app.dependency_overrides[get_market_data_loader] = lambda: FakeLoader(md)
    app.dependency_overrides[get_minute_archive] = lambda: FakeMinuteArchive(md)
    created = client.post("/api/replays", json={"formula": "rank(close)", **_RUN}, headers=headers)
    assert created.status_code == 201, created.text
    replay_id = created.json()["id"]

    _use_client("A realistic run: returns were modest after whole-lot rounding and commission.")
    resp = client.post(f"/api/replays/{replay_id}/summary?lang=en", headers=headers)
    assert resp.status_code == 200, resp.text
    assert resp.json()["lang"] == "en"

    # GET возвращает сохраненное краткое описание и не вызывает LLM.
    detail = client.get(f"/api/replays/{replay_id}", headers=headers).json()
    assert detail["ai_summary"] == {
        "en": "A realistic run: returns were modest after whole-lot rounding and commission."
    }
