"""Сетевая граница: уровень data разрешает исходящие соединения, а уровень operators блокирует их.

Это прямая проверка того, что data-расширение действительно может обратиться во
внешнюю сеть. Тест выполняет настоящий запрос к example.com, зарезервированному
IANA домену для примеров. Согласно решению этапа 6, тест запускается везде: мы
принимаем редкие сбои внешней сети вместо дополнительного условия запуска, потому
что цель запроса не содержит секретов и не имеет ограничений по частоте.
"""

from __future__ import annotations

import numpy as np
import pytest

from backend.plugins import sandbox
from backend.plugins.errors import PluginExecutionError

_FETCH = """
import urllib.request
import numpy as np


def f(x):
    with urllib.request.urlopen("https://example.com", timeout=10) as resp:
        ok = resp.status == 200
    return x * (1.0 if ok else 0.0)
"""


def test_network_allowed_when_permitted(requires_network: None) -> None:
    x = np.ones((2, 2))
    out = sandbox.run_operator(_FETCH, "f", [x], allow_network=True)
    np.testing.assert_allclose(out, x)  # GET-запрос успешен -> умножение на 1.0


def test_network_blocked_when_not_permitted() -> None:
    with pytest.raises(PluginExecutionError):
        sandbox.run_operator(_FETCH, "f", [np.ones((2, 2))], allow_network=False)
