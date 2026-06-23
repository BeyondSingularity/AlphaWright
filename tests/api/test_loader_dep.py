"""Стык токена и загрузчика данных (``get_market_data_loader``), проверяемый напрямую.

Тест покрывает часть полного сценария бэктеста, которую пропускают тесты с
синтетическим загрузчиком: загрузчик строится из сохраненного зашифрованного токена
пользователя. БД и сеть не нужны, потому что подключение устанавливается лениво.
"""

from __future__ import annotations

import pytest
from fastapi import HTTPException

from backend.api.deps import get_market_data_loader
from backend.api.models.user import User
from backend.api.security import encrypt_token
from backend.data.market_data import MarketDataLoader


def test_loader_requires_a_token() -> None:
    user = User(email="x@example.com", hashed_password="h", tinvest_token_encrypted=None)
    with pytest.raises(HTTPException) as exc:
        get_market_data_loader(user)
    assert exc.value.status_code == 400


def test_loader_built_from_decrypted_token() -> None:
    user = User(
        email="y@example.com",
        hashed_password="h",
        tinvest_token_encrypted=encrypt_token("real-token"),
    )
    loader = get_market_data_loader(user)
    assert isinstance(loader, MarketDataLoader)
