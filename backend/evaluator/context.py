"""Контекст вычисления: сопоставление входных узлов AST с данными.

Слой данных передаёт сюда только **сырые** матрицы (DATA_LAYER.md), но словарь
Kakushadze также использует **производные** входы. Их построение выполняется
на стороне модуля вычисления. :class:`EvalContext` создаётся один раз по
:class:`MarketData` и возвращает данные для всех входных узлов, которые могут
встретиться при обходе AST:

- ``open/high/low/close`` — сырые данные, передаются без изменений.
- ``volume`` — объём в **штуках**: ``volume_lots × lot``. Брокер передаёт объём
  в лотах, а ``volume`` у Kakushadze означает количество акций, поэтому
  межинструментальное сравнение выполняется по фактическому числу бумаг.
- ``returns`` — доходность от закрытия к закрытию:
  ``close / delay(close, 1) - 1``.
- ``vwap`` — приближение ``(high + low + close) / 3``, поскольку внутридневные
  данные здесь не используются.
- ``cap`` — ``issue_size × close``. Значение ``issue_size`` берётся текущим;
  ограничения этого подхода описаны в DATA_LAYER.
- ``advN`` — средний рублёвый оборот за последние N дней:
  ``close × volume_shares``.
- ``IndClass.<level>`` — группировка по сектору для ``indneutralize``. Уровни
  industry и subindustry приближённо сводятся к сектору, поскольку в данных
  MOEX нет более детальной отраслевой классификации.

Справочные векторы по инструментам (``lot``/``issue_size``) при необходимости
расширяются вдоль оси T.
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from backend.data.market_data import MarketData
from backend.dsl.ast_nodes import Qualifier
from backend.evaluator import operators
from backend.plugins import sandbox
from backend.plugins.registry import DataImpl, PluginRegistry
from backend.types import Field


class EvalContext:
    """Возвращает данные для входных узлов AST: ``Input``, ``AdvInput`` и ``IndClassRef``."""

    def __init__(self, md: MarketData, registry: PluginRegistry | None = None) -> None:
        self._md = md
        self.shape = md.shape
        self.registry = registry
        lot = np.asarray(md.lot_sizes, dtype=np.float64)[np.newaxis, :]
        issue = np.asarray(md.issue_sizes, dtype=np.float64)[np.newaxis, :]
        self._volume_shares = md.volume * lot
        self._turnover = md.close * self._volume_shares
        self._inputs: dict[str, Field] = {
            "open": md.open,
            "high": md.high,
            "low": md.low,
            "close": md.close,
            "volume": self._volume_shares,
            "returns": _returns(md.close),
            "vwap": (md.high + md.low + md.close) / 3.0,
            "cap": issue * md.close,
        }
        self._adv_cache: dict[int, Field] = {}
        self._groups = np.asarray(md.sectors, dtype=np.object_)
        self._tickers = list(md.tickers)
        self._timestamps_iso = md.timestamps.strftime("%Y-%m-%d").tolist()
        self._plugin_cache: dict[tuple[Qualifier, str], Field] = {}

    def input(self, name: str) -> Field:
        """Матрица для простого именованного входа: ``close``, ``vwap``, ``cap`` и т. д."""
        try:
            return self._inputs[name]
        except KeyError as exc:  # pragma: no cover
            raise KeyError(f"unknown input {name!r}") from exc

    def plugin_input(self, qualifier: Qualifier, name: str) -> Field:
        """Входной узел plugin-источника данных (owner::lib::sentiment), выполняемый через sandbox.

        Источник данных по тикерам запускается один раз для всего набора инструментов,
        в порядке ``md.tickers``; поэтому возвращаемая матрица T×N уже выровнена.
        Результат кэшируется для каждой пары ``(qualifier, name)``, чтобы формула,
        которая использует этот вход дважды, не загружала данные повторно.
        """
        key = (qualifier, name)
        if key not in self._plugin_cache:
            self._plugin_cache[key] = self._evaluate_data_source(qualifier, name)
        return self._plugin_cache[key]

    def _evaluate_data_source(self, qualifier: Qualifier, name: str) -> Field:
        assert self.registry is not None
        member = self.registry.member(qualifier, name)
        assert member is not None and isinstance(member.impl, DataImpl)  # проверено при компиляции
        matrix = sandbox.run_data_source(
            member.impl.source,
            member.impl.entry,
            self._tickers,
            self._timestamps_iso,
            allow_network=member.impl.allow_network,
        )
        if matrix.shape != self.shape:
            from backend.plugins.errors import PluginExecutionError

            raise PluginExecutionError(
                f"data source {qualifier}::{name} returned shape {matrix.shape}, "
                f"expected {self.shape}"
            )
        return matrix

    def adv(self, window: int) -> Field:
        """Средний дневной оборот в рублях за последние ``window`` дней, с кэшированием."""
        if window not in self._adv_cache:
            self._adv_cache[window] = operators.trailing_mean(self._turnover, window)
        return self._adv_cache[window]

    def groups(self, level: str) -> NDArray[np.object_]:
        """Метки групп для ``indneutralize``; все уровни отображаются в сектор."""
        return self._groups


def _returns(close: Field) -> Field:
    """Доходность от закрытия к закрытию: close / delay(close, 1) - 1; строка 0 — прогрев с NaN."""
    prev = np.full_like(close, np.nan)
    prev[1:] = close[:-1]
    with np.errstate(divide="ignore", invalid="ignore"):
        return close / prev - 1.0
