"""Эталонные демонстрационные библиотеки: по одной для каждого уровня расширений.

Эти библиотеки используются как развернутые примеры в разделе ВКР, а также входят
в начальный каталог нового экземпляра системы (``scripts/seed_demo_plugins.py``):

- ``stats`` (**alias**) — z-score и momentum, реализованные как чистые композиции
  DSL. Новый код не выполняется; библиотеку можно использовать даже в публичном
  экземпляре уровня ``aliases``.
- ``indicators`` (**operator**) — ``ema``, экспоненциальная скользящая средняя.
  EMA является рекурсивным фильтром с неограниченной историей, поэтому ее нельзя
  выразить конечным псевдонимом. Этот пример показывает случай, когда действительно
  требуется отдельный код, выполняемый в песочнице.
- ``altdata`` (**data**) — ``sentiment``, выполняющий настоящий HTTP GET и
  возвращающий случайный шум. Смысл примера именно в сетевом запросе: уровень
  ``data`` разрешает исходящие соединения, а тот же самый модуль на уровне
  ``operators`` завершился бы ошибкой, поскольку песочница блокирует сеть.
  Возможность исходящих соединений и является главным отличием двух уровней,
  выполняющих код, поэтому пример демонстрирует ее напрямую. Значения шума
  намеренно не несут содержательного смысла.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from backend.plugins.tiers import PluginKind


@dataclass(frozen=True)
class DemoLibrary:
    """Готовая к установке демонстрационная библиотека: манифест и код."""

    manifest: dict[str, Any]
    payload: str

    @property
    def kind(self) -> PluginKind:
        return PluginKind(self.manifest["kind"])


# --- alias: stats (безопасен по построению) ----------------------------------
STATS = DemoLibrary(
    manifest={
        "name": "stats",
        "kind": "alias",
        "version": "1.0.0",
        "description": "Statistical alias helpers, composed from built-in operators.",
        "members": [
            {
                "name": "zscore",
                "doc": "Rolling z-score of x over the trailing d days.",
                "params": [["x", "field"], ["d", "scalar"]],
                "body": "(x - sum(x, d) / d) / stddev(x, d)",
            },
            {
                "name": "momentum",
                "doc": "d-day price change of x.",
                "params": [["x", "field"], ["d", "scalar"]],
                "body": "x - delay(x, d)",
            },
        ],
    },
    payload="",
)


# --- operator: indicators (Python-код, выполняемый в песочнице) --------------
_INDICATORS_SRC = '''
import numpy as np


def ema(x, d):
    """Экспоненциальная скользящая средняя с периодом d.
    Это рекурсивный фильтр, поэтому его нельзя выразить конечной композицией
    встроенных операторов; требуется отдельная реализация на Python.
    """
    span = int(d)
    alpha = 2.0 / (span + 1.0)
    out = np.full_like(x, np.nan)
    out[0] = x[0]
    for t in range(1, x.shape[0]):
        out[t] = alpha * x[t] + (1.0 - alpha) * out[t - 1]
    return out
'''

INDICATORS = DemoLibrary(
    manifest={
        "name": "indicators",
        "kind": "operator",
        "version": "1.0.0",
        "description": "Technical indicators that need real code (e.g. recursive EMA).",
        "members": [
            {
                "name": "ema",
                "doc": "Exponential moving average over a span of d days.",
                "params": ["field", "scalar"],
                "result": "field",
                "entry": "ema",
            }
        ],
    },
    payload=_INDICATORS_SRC,
)


# --- data: altdata (Python-код в песочнице; демонстрирует исходящие соединения)
_ALTDATA_SRC = """
import urllib.request

import numpy as np


def sentiment(ticker, timestamps):
   # Ключевая возможность уровня data — доступ к сети. Реальный источник sentiment
    # загружал бы оценки для каждого тикера из API; этот демонстрационный пример
    # только подтверждает наличие исходящего соединения. Он выполняет GET-запрос
    # (на уровне operators он был бы заблокирован), а затем возвращает случайный шум.
    # Сами значения не важны; важен факт сетевого запроса.
    # В реальном расширении автор, вероятно, использовал бы `requests`, но здесь
    # применяется стандартный urllib, чтобы не добавлять внешнюю зависимость.
    with urllib.request.urlopen("https://example.com", timeout=10):
        pass
    return np.random.default_rng().standard_normal(len(timestamps))
"""

ALTDATA = DemoLibrary(
    manifest={
        "name": "altdata",
        "kind": "data",
        "version": "1.0.0",
        "description": "A demo data source that fetches over the network (then returns noise).",
        "members": [
            {
                "name": "sentiment",
                "doc": "Makes an HTTP GET (proving data-tier egress), returns a noise series.",
                "entry": "sentiment",
            }
        ],
    },
    payload=_ALTDATA_SRC,
)


#: The full demo catalog, in tier order.
DEMO_LIBRARIES: tuple[DemoLibrary, ...] = (STATS, INDICATORS, ALTDATA)
