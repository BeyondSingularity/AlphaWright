"""Запуск пользовательского Python-кода в изолированном подпроцессе.

Это граница безопасности для уровней, выполняющих код. Функция расширения не
запускается в процессе сервера: она выполняется в короткоживущем дочернем процессе
(``_worker.py``), которому передаются очищенное окружение, лимиты CPU и памяти,
тайм-аут по реальному времени и, для уровня ``operators``, отключенная сеть.
Сетевой доступ разрешен только на уровне ``data``.

Такая изоляция является эшелонированной защитой, а не формальным доказательством
безопасности. Она закрывает очевидные пути утечки данных
и ограничивает последствия ошибок, но не рассчитана на целенаправленные атаки
с использованием нативного кода. Поэтому уровни, выполняющие код, доступны только
в закрытом экземпляре системы после проверки оператором.
"""

from __future__ import annotations

import io
import os
import pickle
import resource
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from backend.plugins.errors import PluginExecutionError
from backend.types import Field

_WORKER = str(Path(__file__).with_name("_worker.py"))

#: Достаточно мягкие ограничения для реальных вычислений над массивами, но достаточно
#: строгие, чтобы остановить неконтролируемое выполнение.
_CPU_SECONDS = 10
_ADDRESS_SPACE_BYTES = 2 * 1024 * 1024 * 1024  # 2 GiB
_WALL_TIMEOUT_SECONDS = 15


def _limit_resources() -> None:  # pragma: no cover - выполняется в дочернем процессе до exec
    resource.setrlimit(resource.RLIMIT_CPU, (_CPU_SECONDS, _CPU_SECONDS))
    resource.setrlimit(resource.RLIMIT_AS, (_ADDRESS_SPACE_BYTES, _ADDRESS_SPACE_BYTES))


def run_operator(
    source: str, entry: str, args: Sequence[float | Field], *, allow_network: bool
) -> Field:
    """Выполняет ``entry(*args)`` из ``source`` в песочнице и возвращает массив (T, N)."""
    job = {
        "mode": "operator",
        "source": source,
        "entry": entry,
        "args": list(args),
        "allow_network": allow_network,
    }
    return _invoke(job, what=f"operator {entry!r}")


def run_data_source(
    source: str,
    entry: str,
    tickers: Sequence[str],
    timestamps: Sequence[str],
    *,
    allow_network: bool,
) -> Field:
    """Вызывает ``entry`` для каждого тикера и возвращает объединенный массив (T, N)."""
    job = {
        "mode": "data",
        "source": source,
        "entry": entry,
        "tickers": list(tickers),
        "timestamps": list(timestamps),
        "allow_network": allow_network,
    }
    return _invoke(job, what=f"data source {entry!r}")


def _invoke(job: dict[str, object], *, what: str) -> Field:
    payload = pickle.dumps(job)
    try:
        completed = subprocess.run(
            [sys.executable, _WORKER],
            input=payload,
            capture_output=True,
            env={"PATH": os.environ.get("PATH", "")},
            preexec_fn=_limit_resources,
            timeout=_WALL_TIMEOUT_SECONDS,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise PluginExecutionError(f"{what} timed out after {_WALL_TIMEOUT_SECONDS}s") from exc

    if completed.returncode != 0:
        detail = completed.stderr.decode("utf-8", "replace").strip() or "no error output"
        raise PluginExecutionError(f"{what} failed:\n{detail}")
    return _decode(completed.stdout, what)


def _decode(raw: bytes, what: str) -> NDArray[np.float64]:
    try:
        array = np.load(io.BytesIO(raw), allow_pickle=False)
    except Exception as exc:  # noqa: BLE001 - любой некорректный вывод считается ошибкой выполнения
        raise PluginExecutionError(f"{what} returned an unreadable result") from exc
    return np.asarray(array, dtype=np.float64)
