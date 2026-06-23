"""Базовые механизмы безопасности: хэширование паролей, JWT и шифрование брокерских токенов.

В модуле решаются три разные задачи работы с секретами, и для каждой используется
подходящий механизм:

- **Пароли** хэшируются односторонне с помощью argon2id через ``pwdlib``. Исходный
  пароль не восстанавливается: при входе введенное значение заново хэшируется
  и сравнивается с сохраненным хэшем.
- **Сессии** используют подписанный JWT через PyJWT и HMAC. В токене хранится id
  пользователя; серверу не нужно отдельное хранилище сессий, а защита от подмены
  обеспечивается секретом подписи.
- **T-Invest токен** шифруется симметричным алгоритмом Fernet. В отличие от пароля,
  этот токен нужно восстанавливать: сервис использует его для загрузки данных.
  Поэтому он хранится в обратимо зашифрованном виде и расшифровывается только
  в момент выполнения операций, которым он необходим.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import jwt
from cryptography.fernet import Fernet
from jwt.exceptions import InvalidTokenError
from pwdlib import PasswordHash

from backend.api.config import get_settings

_password_hash = PasswordHash.recommended()


class CredentialsError(Exception):
    """Возникает, если JWT отсутствует, некорректен, истек или не содержит пояснение.

    Исключение оборачивает ошибки PyJWT, чтобы проверка доступа
    (``deps.get_current_user``) работала с одним типом ошибки, не зависящим
    напрямую от конкретной JWT-библиотеки.
    """


def hash_password(password: str) -> str:
    """Хэширует пароль в открытом виде с помощью argon2id."""
    return _password_hash.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    """Проверяет пароль в открытом виде по сохраненному хэшу."""
    return _password_hash.verify(password, hashed)


def create_access_token(user_id: int) -> str:
    """Создает подписанный JWT с id пользователя в subject и сроком действия."""
    settings = get_settings()
    expire = datetime.now(UTC) + timedelta(minutes=settings.jwt_expire_minutes)
    payload = {"sub": str(user_id), "exp": expire}
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> int:
    """Проверяет JWT и возвращает id пользователя либо вызывает :class:`CredentialsError`."""
    settings = get_settings()
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
        return int(payload["sub"])
    except (InvalidTokenError, KeyError, ValueError) as exc:
        raise CredentialsError("could not validate credentials") from exc


def _fernet() -> Fernet:
    return Fernet(get_settings().fernet_key.encode())


def encrypt_token(plaintext: str) -> str:
    """Шифрует брокерский токен для хранения."""
    return _fernet().encrypt(plaintext.encode()).decode()


def decrypt_token(ciphertext: str) -> str:
    """Расшифровывает сохраненный брокерский токен."""
    return _fernet().decrypt(ciphertext.encode()).decode()
