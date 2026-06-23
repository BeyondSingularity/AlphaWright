"""
Инвариант безопасности: уровень с выполнением кода не может
сочетаться с открытой регистрацией.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from backend.api.config import Settings
from backend.plugins import PluginTier


@pytest.mark.parametrize("tier", [PluginTier.OPERATORS, PluginTier.DATA])
def test_code_tier_with_open_registration_refuses_to_construct(tier: PluginTier) -> None:
    with pytest.raises(ValidationError):
        Settings(plugins=tier, registration_open=True)


@pytest.mark.parametrize("tier", [PluginTier.OPERATORS, PluginTier.DATA])
def test_code_tier_with_closed_registration_is_ok(tier: PluginTier) -> None:
    assert Settings(plugins=tier, registration_open=False).plugins is tier


@pytest.mark.parametrize("tier", [PluginTier.OFF, PluginTier.ALIASES])
def test_safe_tiers_allow_open_registration(tier: PluginTier) -> None:
    assert Settings(plugins=tier, registration_open=True).registration_open is True
