"""Сквозная проверка: расширения компилируются и вычисляются настоящим вычислителем.

Основные случаи используют офлайн-расширения: демонстрационные ``stats``/``indicators``
и синтетический источник данных без сети. Поэтому тесты остаются быстрыми и
детерминированными. Поставляемый демонстрационный ``altdata`` действительно обращается
к сети, поэтому для него есть отдельный тест внизу файла.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from backend.data.market_data import MarketData
from backend.dsl import compile_formula
from backend.dsl.errors import DslTypeError
from backend.evaluator import evaluate
from backend.plugins import Manifest, PluginRegistry, PluginTier, load_library
from backend.plugins.demo import ALTDATA, INDICATORS, STATS

# Синтетический источник данных: без сети, детерминированный, работает для любого тикера.
_SYNTH_DATA = Manifest.from_dict(
    {"name": "feed", "kind": "data", "members": [{"name": "noise", "entry": "noise"}]}
)
_SYNTH_SRC = (
    "import numpy as np\n"
    "def noise(ticker, timestamps):\n"
    "    base = float(sum(ord(c) for c in ticker))\n"
    "    return base + np.arange(len(timestamps), dtype=float)\n"
)


def _market_data(t: int = 10, tickers: tuple[str, ...] = ("SBER", "GAZP", "LKOH")) -> MarketData:
    n = len(tickers)
    idx = pd.bdate_range("2024-01-01", periods=t)
    rng = np.random.default_rng(1)
    close = 100.0 + np.cumsum(rng.standard_normal((t, n)), axis=0)
    return MarketData(
        timestamps=idx,
        tickers=tickers,
        figis=tuple(f"F_{x}" for x in tickers),
        sectors=("financial", "energy", "energy"),
        issue_sizes=tuple(10 for _ in tickers),
        lot_sizes=tuple(1 for _ in tickers),
        open=close,
        high=close,
        low=close,
        close=close,
        volume=rng.uniform(1_000.0, 5_000.0, (t, n)),
    )


@pytest.fixture(scope="module")
def registry() -> PluginRegistry:
    libs = [
        load_library("me", Manifest.from_dict(STATS.manifest), STATS.payload, PluginTier.DATA),
        load_library(
            "me", Manifest.from_dict(INDICATORS.manifest), INDICATORS.payload, PluginTier.DATA
        ),
        load_library("me", _SYNTH_DATA, _SYNTH_SRC, PluginTier.DATA),
    ]
    return PluginRegistry(libs, current_user="me")


@pytest.mark.parametrize(
    "formula",
    [
        "stats::zscore(close, 5)",
        "stats::momentum(close, 3)",
        "indicators::ema(close, 4)",
        "rank(feed::noise)",
        "me::indicators::ema(close, 3) + rank(close)",
        "feed::noise * stats::zscore(volume, 4)",
    ],
)
def test_plugin_formulas_evaluate(formula: str, registry: PluginRegistry) -> None:
    md = _market_data()
    signal = evaluate(compile_formula(formula, registry), md, registry)
    assert signal.shape == md.shape
    assert np.isfinite(signal).any()


def test_alias_matches_manual_composition(registry: PluginRegistry) -> None:
    md = _market_data()
    via_alias = evaluate(compile_formula("stats::momentum(close, 3)", registry), md, registry)
    via_builtin = evaluate(compile_formula("close - delay(close, 3)"), md)
    np.testing.assert_allclose(via_alias, via_builtin, equal_nan=True)


def test_plugin_call_wrong_arg_type_is_type_error(registry: PluginRegistry) -> None:
    # Второй аргумент ema должен быть константным скалярным окном. Field отклоняется
    # по объявленной сигнатуре расширения еще до выполнения кода.
    with pytest.raises(DslTypeError, match="must be"):
        compile_formula("indicators::ema(close, close)", registry)


def test_unknown_plugin_without_registry_is_type_error() -> None:
    with pytest.raises(DslTypeError, match="unknown operator"):
        compile_formula("stats::zscore(close, 5)")  # no scope → built-ins only


def test_altdata_demo_fetches_over_network(requires_network: None) -> None:
    """The shipped data demo really makes an HTTP GET (data-tier egress) and runs."""
    lib = load_library("me", Manifest.from_dict(ALTDATA.manifest), ALTDATA.payload, PluginTier.DATA)
    reg = PluginRegistry([lib], current_user="me")
    md = _market_data()
    signal = evaluate(compile_formula("rank(altdata::sentiment)", reg), md, reg)
    assert signal.shape == md.shape
    assert np.isfinite(signal).any()
