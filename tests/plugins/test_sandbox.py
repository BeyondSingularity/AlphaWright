"""Подпроцесс песочницы: выполняет вычисления, возвращает ошибки и применяет ограничения."""

from __future__ import annotations

import numpy as np
import pytest

from backend.plugins import sandbox
from backend.plugins.errors import PluginExecutionError

_MUL = "import numpy as np\ndef f(x, d):\n    return x * d\n"


def test_operator_computes() -> None:
    x = np.arange(6.0).reshape(3, 2)
    out = sandbox.run_operator(_MUL, "f", [x, 2.0], allow_network=False)
    np.testing.assert_allclose(out, x * 2.0)


def test_operator_failure_is_execution_error() -> None:
    src = "def f(x):\n    raise ValueError('boom')\n"
    with pytest.raises(PluginExecutionError, match="failed"):
        sandbox.run_operator(src, "f", [np.zeros((2, 2))], allow_network=False)


def test_missing_callable_is_execution_error() -> None:
    with pytest.raises(PluginExecutionError):
        sandbox.run_operator("g = 1\n", "f", [np.zeros((2, 2))], allow_network=False)


def test_data_source_stacks_per_ticker_columns() -> None:
    src = "import numpy as np\ndef s(ticker, ts):\n    return np.arange(len(ts), dtype=float)\n"
    out = sandbox.run_data_source(
        src, "s", ["A", "B", "C"], ["2024-01-01", "2024-01-02"], allow_network=True
    )
    assert out.shape == (2, 3)
    np.testing.assert_allclose(out[:, 0], [0.0, 1.0])


def test_data_source_wrong_length_is_execution_error() -> None:
    src = "import numpy as np\ndef s(ticker, ts):\n    return np.zeros(1)\n"  # неверная длина
    with pytest.raises(PluginExecutionError):
        sandbox.run_data_source(src, "s", ["A"], ["d1", "d2", "d3"], allow_network=True)


def test_timeout_is_execution_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sandbox, "_WALL_TIMEOUT_SECONDS", 1)
    src = "def f(x):\n    while True:\n        pass\n"
    with pytest.raises(PluginExecutionError, match="timed out"):
        sandbox.run_operator(src, "f", [np.zeros((2, 2))], allow_network=False)


def test_cpu_limit_kills_runaway(monkeypatch: pytest.MonkeyPatch) -> None:
    # Уменьшаем лимит CPU примерно до 1 с, ниже wall-timeout, чтобы busy loop был
    # завершен по RLIMIT_CPU, а не по реальному времени. Это достаточно быстро для
    # обычного пула тестов.
    monkeypatch.setattr(sandbox, "_CPU_SECONDS", 1)
    src = "def f(x):\n    while True:\n        pass\n"
    with pytest.raises(PluginExecutionError):
        sandbox.run_operator(src, "f", [np.zeros((2, 2))], allow_network=False)


def test_memory_limit_blocks_huge_allocation() -> None:
    # Запрашивается около 80 ГиБ при лимите адресного пространства 2 ГиБ:
    # в дочернем процессе возникает MemoryError.
    src = "import numpy as np\ndef f(x):\n    return np.ones((100_000, 100_000))\n"
    with pytest.raises(PluginExecutionError):
        sandbox.run_operator(src, "f", [np.zeros((2, 2))], allow_network=False)
