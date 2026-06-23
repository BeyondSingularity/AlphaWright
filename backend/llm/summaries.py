"""Пояснения простым языком: помеченные как вспомогательные AI-описания.

Обе функции используют единый минималистичный клиент: принимают объект
(формулу или метрики результата) и возвращают короткое объяснение простым языком
в выбранной локали.

:func:`summarize_metrics` обслуживает и backtest, и replay. Оба режима возвращают
одинаковый набор метрик, поэтому одной функции с параметром ``kind`` достаточно
для описания обоих уровней реалистичности. Forward-test исключен: у него нет
фиксированного объекта метрик.

Эти пояснения не проходят валидацию, так как являются свободным текстом. API
лениво сохраняет их в строке результата отдельно для каждой локали. Они всегда
показываются рядом с исходными достоверными данными, но никогда не заменяют их.
Инструкция для пояснения метрик ограничивает модель объяснением и не допускает
инвестиционных рекомендаций; см. prompts.py.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from backend.llm.client import LlmClient
from backend.llm.prompts import build_alpha_summary_system, build_metrics_summary_system

#: Локали, для которых доступны пояснения.
#: Соответствует i18n приложения: RU по умолчанию, EN.
ACCEPTED_LANGS = ("ru", "en")

# "Человеческие" названия метрик, см. backend/backtest/metrics.py.
# Порядок соответствует порядку отображения.
_METRIC_LABELS: dict[str, str] = {
    "total_return": "Total return",
    "ann_return": "Annualized return",
    "ann_volatility": "Annualized volatility",
    "sharpe": "Sharpe ratio",
    "max_drawdown": "Max drawdown",
    "avg_turnover": "Average daily turnover",
    "total_cost": "Total cost (fees)",
}


def summarize_alpha(client: LlmClient, formula: str, lang: str) -> str:
    """Краткое пояснение экономического смысла ``formula`` на языке ``lang``."""
    return client.complete(build_alpha_summary_system(lang), f"Formula:\n{formula}").text.strip()


def summarize_metrics(client: LlmClient, metrics: Mapping[str, Any], lang: str, kind: str) -> str:
    """Пояснение метрик результата ``metrics`` простым языком на языке ``lang``.

    ``kind`` принимает значение ``"backtest"`` или ``"replay"``. Backtest и replay
    возвращают один и тот же набор итоговых метрик, поэтому эта функция обслуживает
    оба режима. ``kind`` выбирает только формулировку уровня реалистичности в
    инструкции для модели: идеализированный расчет или дискретная торговля с
    лотами, денежным остатком и комиссией.
    """
    user = "Result metrics:\n" + _render_metrics(metrics)
    return client.complete(build_metrics_summary_system(lang, kind), user).text.strip()


def _render_metrics(metrics: Mapping[str, Any]) -> str:
    lines = []
    for key, label in _METRIC_LABELS.items():
        if key in metrics:
            value = metrics[key]
            lines.append(f"- {label}: {'n/a' if value is None else value}")
    return "\n".join(lines)
