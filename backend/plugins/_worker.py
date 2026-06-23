"""Рабочий процесс песочницы: выполняет одну функцию пользовательского расширения
и выводит результат.

Этот модуль запускается ``sandbox.py`` как отдельный процесс и не импортируется
сервером. Он намеренно сделан самодостаточным: используются только стандартная
библиотека Python и NumPy, без импортов из проекта. Благодаря этому модуль можно
запускать по пути к файлу в минимальном окружении.

Протокол работы следующий: на stdin поступает pickle-объект с описанием задания.
Его формирует родительский процесс, поэтому десериализация здесь считается
доверенной. Полученный массив NumPy записывается в stdout через ``np.save``.
Родительский процесс читает его с ``allow_pickle=False``, поэтому вредоносное
расширение не может передать наружу pickle-объект. Ошибки записываются в stderr,
а процесс завершается с ненулевым кодом.

Основная изоляция — очищенное окружение, ограничения CPU и памяти, а также
тайм-аут — задается родительским процессом при запуске этого процесса. В данном
модуле дополнительно может отключаться модуль ``socket``. Это дополнительная мера
защиты для уровня ``operators`` без доступа к сети, но она не является строгой
границей безопасности против целенаправленной атаки;
"""

from __future__ import annotations

import io
import pickle
import socket
import sys
import traceback
from typing import Any

import numpy as np


def _block_network() -> None:
    """Отключает сетевой слой по мере возможности для уровня operators."""

    def _denied(*_args: object, **_kwargs: object) -> object:
        raise OSError("network access is disabled for this plugin tier")

    socket.socket = _denied  # type: ignore[assignment, misc]
    socket.create_connection = _denied  # type: ignore[assignment]


def _run(job: dict[str, Any]) -> np.ndarray:
    namespace: dict[str, Any] = {}
    exec(compile(job["source"], "<plugin>", "exec"), namespace)  # noqa: S102 — the sandbox is the boundary
    entry = namespace.get(job["entry"])
    if not callable(entry):
        raise RuntimeError(f"plugin defines no callable {job['entry']!r}")

    if job["mode"] == "operator":
        result = entry(*job["args"])
        return np.asarray(result, dtype=np.float64)

    # data: вызываем функцию для каждого инструмента и объединяем результаты в T×N.
    timestamps = job["timestamps"]
    columns = []
    for ticker in job["tickers"]:
        col = np.asarray(entry(ticker, timestamps), dtype=np.float64)
        if col.shape != (len(timestamps),):
            raise RuntimeError(
                f"data source returned shape {col.shape} for {ticker!r}, "
                f"expected ({len(timestamps)},)"
            )
        columns.append(col)
    return np.column_stack(columns) if columns else np.empty((len(timestamps), 0))


def main() -> int:
    job = pickle.load(sys.stdin.buffer)  # noqa: S301 — данные сформированы родительским процессом
    if not job.get("allow_network", False):
        _block_network()
    try:
        result = _run(job)
    except BaseException:  # noqa: BLE001 — выводим любую ошибку расширения как текст
        traceback.print_exc()
        return 1
    buffer = io.BytesIO()
    np.save(buffer, result, allow_pickle=False)
    sys.stdout.buffer.write(buffer.getvalue())
    sys.stdout.buffer.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
