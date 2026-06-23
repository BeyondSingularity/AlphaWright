"""Зависимости FastAPI: сессия БД на время запроса и проверка доступа.

``get_current_user`` делает эндпоинт защищенным: если указать эту функцию
как зависимость, для запроса потребуется действительный bearer JWT, а обработчик
получит строку :class:`User`. При отсутствии токена, а также при недействительном
или истекшем токене возвращается ``401``.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import or_, select
from sqlalchemy.orm import Session
from t_tech.invest import RequestError

from backend.api.config import get_settings
from backend.api.db import SessionLocal
from backend.api.models.library import Library
from backend.api.models.user import User
from backend.api.security import CredentialsError, decode_access_token, decrypt_token
from backend.data.cache import DataCache
from backend.data.market_data import MarketDataLoader
from backend.data.minute_archive import MinuteArchive
from backend.data.tinvest.candles import CandlesClient
from backend.data.tinvest.client import TinvestClient, TinvestConfig
from backend.data.tinvest.instruments import InstrumentsClient
from backend.data.tinvest.sandbox import SandboxClient
from backend.llm.client import LlmClient
from backend.plugins import (
    PluginError,
    PluginKind,
    PluginRegistry,
    PluginTier,
    load_library,
    tier_allows,
)
from backend.plugins.manifest import Manifest

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="api/auth/login")


def get_db() -> Iterator[Session]:
    """Выдает сессию базы данных и закрывает ее после завершения запроса."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


DbSession = Annotated[Session, Depends(get_db)]


def get_current_user(token: Annotated[str, Depends(oauth2_scheme)], db: DbSession) -> User:
    """Определяет текущего пользователя по bearer-токену или возвращает ``401``."""
    credentials_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        user_id = decode_access_token(token)
    except CredentialsError:
        raise credentials_error from None
    user = db.get(User, user_id)
    if user is None or user.disabled:
        raise credentials_error
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def get_plugin_registry(user: CurrentUser, db: DbSession) -> PluginRegistry:
    """Формирует область доступных плагинов для пользователя.

    В нее входят библиотеки самого пользователя и общие библиотеки, отфильтрованные
    по текущему уровню доступа к плагинам. Один и тот же объект используется и на
    этапе компиляции как :class:`Scope` с сигнатурами, и во время выполнения для
    поиска реализаций.

    Сохраненная библиотека, которая больше не загружается или запрещена текущим
    уровнем доступа, просто не попадает в активную область. Поэтому она не ломает
    формулы, которые с ней не связаны. ``user.username`` передается в registry,
    чтобы сокращенная запись ``lib::member`` разрешалась в библиотеку текущего
    пользователя.
    """
    tier = get_settings().plugins
    if tier is PluginTier.OFF:
        return PluginRegistry([], user.username)
    rows = db.execute(
        select(Library, User.username)
        .join(User, Library.owner_user_id == User.id)
        .where(or_(Library.owner_user_id == user.id, Library.visibility == "shared"))
    ).all()
    libraries = []
    for row, owner_username in rows:
        if not tier_allows(tier, PluginKind(row.kind)):
            continue
        try:
            manifest = Manifest.from_dict(row.manifest)
            libraries.append(load_library(owner_username, manifest, row.payload, tier))
        except PluginError:
            continue  # Библиотека, которая больше не загружается, считается неактивной.
    return PluginRegistry(libraries, user.username)


PluginScope = Annotated[PluginRegistry, Depends(get_plugin_registry)]


def get_market_data_loader(user: CurrentUser) -> MarketDataLoader:
    """Создает загрузчик рыночных данных из сохраненного T-Invest токена пользователя.

    Токен предварительно расшифровывается. Если пользователь еще не указал токен,
    возвращается ``400``. Кэширование общее для всех пользователей, поскольку
    рыночные данные не являются приватными, поэтому достаточно стандартного
    :class:`DataCache`. В тестах эта зависимость полностью заменяется синтетическим
    загрузчиком без обращения к сети.
    """
    if user.tinvest_token_encrypted is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No T-Invest token set. POST your token to /api/auth/me/tinvest-token first.",
        )
    token = decrypt_token(user.tinvest_token_encrypted)
    client = TinvestClient(TinvestConfig(token=token))
    cache = DataCache()
    return MarketDataLoader(
        InstrumentsClient(client, cache=cache), CandlesClient(client, cache=cache)
    )


MarketLoader = Annotated[MarketDataLoader, Depends(get_market_data_loader)]


def get_minute_archive() -> MinuteArchive:
    """Возвращает читатель архива минутных данных для цен исполнения replay на 10:05.

    Здесь архив используется только для чтения: заполнение выполняется отдельной
    задачей ``warm-replay-cache``. В тестах зависимость заменяется синтетическим
    архивом.
    """
    return MinuteArchive(DataCache())


MinuteArchiveDep = Annotated[MinuteArchive, Depends(get_minute_archive)]


def verify_tinvest_token(token: str) -> None:
    """Проверяет T-Invest токен у брокера и возвращает ``400`` при отказе.

    Выполняется самый легкий аутентифицированный запрос — ``users.get_info``.
    Он подходит и для read-only токена рыночных данных. Функция подключена через
    зависимость ``get_token_verifier``, чтобы в тестах ее можно было заменить
    без обращения к сети.
    """
    client = TinvestClient(TinvestConfig(token=token))
    try:
        with client.connect() as services:
            services.users.get_info()  # Самый легкий аутентифицированный запрос.
    except RequestError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="T-Invest could not validate this token.",
        ) from exc


def get_token_verifier() -> Callable[[str], None]:
    """Возвращает проверяющую функцию для токена; в тестах заменяется на no-op."""
    return verify_tinvest_token


TokenVerifier = Annotated[Callable[[str], None], Depends(get_token_verifier)]


def get_sandbox_client(user: CurrentUser) -> SandboxClient:
    """Создает sandbox-клиент из сохраненного sandbox-токена пользователя.

    Токен предварительно расшифровывается. Если пользователь еще не указал
    sandbox-токен, возвращается ``400``. Этот токен отделен от токена рыночных
    данных и используется в сценарии запуска и остановки forward-test: открыть,
    пополнить или закрыть тестовый счет. В тестах зависимость заменяется fake-
    реализацией без обращения к сети.
    """
    if user.sandbox_token_encrypted is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No sandbox token set. POST your token to /api/auth/me/sandbox-token first.",
        )
    token = decrypt_token(user.sandbox_token_encrypted)
    return SandboxClient(TinvestClient(TinvestConfig(token=token)))


SandboxDep = Annotated[SandboxClient, Depends(get_sandbox_client)]


def verify_sandbox_token(token: str) -> None:
    """Проверяет sandbox-токен у брокера и возвращает ``400`` при отказе.

    Для проверки запрашивается список sandbox-счетов. Это метод sandbox API,
    который работает только с sandbox-токеном и тем самым подтверждает его
    корректность. Функция подключена через ``get_sandbox_token_verifier``,
    чтобы в тестах ее можно было заменить без обращения к сети.
    """
    client = TinvestClient(TinvestConfig(token=token))
    try:
        with client.connect() as services:
            services.sandbox.get_sandbox_accounts()
    except RequestError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="T-Invest could not validate this sandbox token.",
        ) from exc


def get_sandbox_token_verifier() -> Callable[[str], None]:
    """Возвращает проверяющую функцию для sandbox-токена; в тестах заменяется на no-op."""
    return verify_sandbox_token


SandboxTokenVerifier = Annotated[Callable[[str], None], Depends(get_sandbox_token_verifier)]


def get_llm_client() -> LlmClient:
    """Создает общий LLM-клиент из настроек; в тестах зависимость заменяется fake-клиентом."""
    return LlmClient.from_settings(get_settings())


LlmClientDep = Annotated[LlmClient, Depends(get_llm_client)]
