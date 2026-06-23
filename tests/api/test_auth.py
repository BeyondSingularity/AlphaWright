"""Тесты аутентификации: регистрация, вход, проверка JWT и зашифрованный токен."""

from __future__ import annotations

from collections.abc import Callable

from fastapi import HTTPException, status
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.api.deps import get_token_verifier
from backend.api.main import app
from backend.api.models.user import User
from tests.api.util import register, register_and_login


def test_register_returns_user(client: TestClient) -> None:
    resp = client.post(
        "/api/auth/register",
        json={"username": "alice", "email": "a@example.com", "password": "password123"},
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["email"] == "a@example.com"
    assert body["username"] == "alice"
    assert body["has_tinvest_token"] is False
    assert "password" not in body and "hashed_password" not in body


def test_password_is_hashed_not_stored_plaintext(client: TestClient, db_session: Session) -> None:
    register(client, "h@example.com", "password123")
    user = db_session.scalar(select(User).where(User.email == "h@example.com"))
    assert user is not None
    assert user.hashed_password != "password123"
    assert user.hashed_password.startswith("$argon2")


def test_duplicate_email_conflicts(client: TestClient) -> None:
    register(client, "dup@example.com")
    resp = client.post(
        "/api/auth/register",
        json={"username": "other", "email": "dup@example.com", "password": "password123"},
    )
    assert resp.status_code == 409


def test_duplicate_username_conflicts(client: TestClient) -> None:
    register(client, "one@example.com", username="taken")
    resp = client.post(
        "/api/auth/register",
        json={"username": "taken", "email": "two@example.com", "password": "password123"},
    )
    assert resp.status_code == 409


def test_short_password_rejected(client: TestClient) -> None:
    resp = client.post(
        "/api/auth/register",
        json={"username": "x", "email": "x@example.com", "password": "short"},
    )
    assert resp.status_code == 422  # min_length из pydantic


def test_login_wrong_password(client: TestClient) -> None:
    register(client, "w@example.com", "password123")
    resp = client.post("/api/auth/login", data={"username": "w@example.com", "password": "wrong"})
    assert resp.status_code == 401


def test_me_requires_auth(client: TestClient) -> None:
    assert client.get("/api/auth/me").status_code == 401
    bad = client.get("/api/auth/me", headers={"Authorization": "Bearer garbage"})
    assert bad.status_code == 401


def test_me_with_valid_token(client: TestClient) -> None:
    headers = register_and_login(client, "me@example.com")
    resp = client.get("/api/auth/me", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["email"] == "me@example.com"


def test_set_tinvest_token_encrypts_and_flips_flag(client: TestClient, db_session: Session) -> None:
    headers = register_and_login(client, "tok@example.com")
    resp = client.post(
        "/api/auth/me/tinvest-token", json={"token": "secret-token"}, headers=headers
    )
    assert resp.status_code == 200
    assert resp.json()["has_tinvest_token"] is True

    user = db_session.scalar(select(User).where(User.email == "tok@example.com"))
    assert user is not None
    assert user.tinvest_token_encrypted is not None
    assert (
        user.tinvest_token_encrypted != "secret-token"
    )  # хранится зашифрованным, не открытым текстом


def test_disabled_user_cannot_authenticate(client: TestClient, db_session: Session) -> None:
    headers = register_and_login(client, "dis@example.com")
    assert client.get("/api/auth/me", headers=headers).status_code == 200

    user = db_session.scalar(select(User).where(User.email == "dis@example.com"))
    assert user is not None
    user.disabled = True
    db_session.commit()

    assert client.get("/api/auth/me", headers=headers).status_code == 401


def test_set_token_rejected_by_broker(client: TestClient) -> None:
    def reject() -> Callable[[str], None]:
        def verify(token: str) -> None:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "T-Invest rejected the token")

        return verify

    app.dependency_overrides[get_token_verifier] = reject  # очищается фикстурой client
    headers = register_and_login(client, "rej@example.com")
    resp = client.post("/api/auth/me/tinvest-token", json={"token": "bad"}, headers=headers)
    assert resp.status_code == 400
