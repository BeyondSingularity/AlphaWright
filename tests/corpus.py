"""Общий доступ к зафиксированному корпусу из 101 альфа-фактора.

Дословное приложение A.1 из Kakushadze (2015) находится в ``alphas_101.txt`` рядом
с этим модулем. Корпус используется и в тестах парсера/проверки типов DSL (этап 2),
и в сквозных тестах вычислителя (этап 3), поэтому загрузчик расположен в корне
``tests``, а не внутри одного из этих пакетов.
"""

from __future__ import annotations

from pathlib import Path

_CORPUS = Path(__file__).with_name("alphas_101.txt")


def load_alphas() -> dict[int, str]:
    """Сопоставляет номер каждого альфа-фактора с текстом формулы из зафиксированного корпуса."""
    out: dict[int, str] = {}
    for line in _CORPUS.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        num, _, formula = line.partition(":")
        out[int(num)] = formula.strip()
    return out
