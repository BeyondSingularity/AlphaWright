"""Аутентификация и учётная запись: регистрация, вход, текущий пользователь и токен брокера."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import or_, select

from backend.api.config import get_settings
from backend.api.deps import CurrentUser, DbSession, SandboxTokenVerifier, TokenVerifier
from backend.api.models.user import User
from backend.api.schemas.auth import SandboxTokenIn, TinvestTokenIn, Token, UserCreate, UserOut
from backend.api.security import (
    create_access_token,
    encrypt_token,
    hash_password,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["auth"])


def _user_out(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        username=user.username,
        email=user.email,
        created_at=user.created_at,
        has_tinvest_token=user.tinvest_token_encrypted is not None,
        has_sandbox_token=user.sandbox_token_encrypted is not None,
    )


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register(payload: UserCreate, db: DbSession) -> UserOut:
    """Создаёт учётную запись. Email и имя пользователя должны быть уникальными.

    Публичная регистрация закрывается, если включён уровень плагинов с выполнением
    кода. Это инвариант безопасности: в таком режиме оператор создаёт учётные записи
    через CLI, а этот эндпоинт возвращает ``403``.

    """
    if not get_settings().registration_open:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Public registration is closed on this server. Ask the operator for an account.",
        )
    clash = db.scalar(
        select(User).where(or_(User.email == payload.email, User.username == payload.username))
    )
    if clash is not None:
        field = "Email" if clash.email == payload.email else "Username"
        raise HTTPException(status.HTTP_409_CONFLICT, f"{field} already registered")
    user = User(
        username=payload.username,
        email=payload.email,
        hashed_password=hash_password(payload.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return _user_out(user)


@router.post("/login", response_model=Token)
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()], db: DbSession) -> Token:
    """Проверяет email из поля ``username`` формы и пароль, затем возвращает bearer JWT."""
    user = db.scalar(select(User).where(User.email == form.username))
    if user is None or not verify_password(form.password, user.hashed_password):
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return Token(access_token=create_access_token(user.id))


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser) -> UserOut:
    """Возвращает данные аутентифицированного пользователя."""
    return _user_out(user)


@router.post("/me/tinvest-token", response_model=UserOut)
def set_tinvest_token(
    payload: TinvestTokenIn, user: CurrentUser, db: DbSession, verify: TokenVerifier
) -> UserOut:
    """Сохраняет T-Invest API-токен пользователя в зашифрованном виде, заменяя прежний.

    Перед сохранением токен проверяется через брокера. Если брокер отклоняет токен,
    возвращается ``400``; такой токен не сохраняется, потому что с ним нельзя
    получать данные.

    """
    verify(payload.token)
    user.tinvest_token_encrypted = encrypt_token(payload.token)
    db.add(user)
    db.commit()
    db.refresh(user)
    return _user_out(user)


@router.post("/me/sandbox-token", response_model=UserOut)
def set_sandbox_token(
    payload: SandboxTokenIn, user: CurrentUser, db: DbSession, verify: SandboxTokenVerifier
) -> UserOut:
    """Сохраняет sandbox-токен T-Invest в зашифрованном виде, заменяя прежний.

    Перед сохранением токен проверяется через брокера. Если брокер отклоняет токен,
    возвращается ``400``. Live forward-test размещает заявки именно с этим токеном;
    обычный токен только для чтения рыночных данных для этого не подходит.

    """
    verify(payload.token)
    user.sandbox_token_encrypted = encrypt_token(payload.token)
    db.add(user)
    db.commit()
    db.refresh(user)
    return _user_out(user)
