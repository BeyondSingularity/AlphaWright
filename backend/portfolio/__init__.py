"""Построение портфеля: сигнал -> целевые веса позиций.
Портфель долларово-нейтрален, сумма абсолютных весов равна 1, веса ограничены сверху.
"""

from __future__ import annotations

from backend.portfolio.construction import target_weights

__all__ = ["target_weights"]
