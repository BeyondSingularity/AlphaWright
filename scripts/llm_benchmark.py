"""Бенчмарк NL→DSL: запускается вручную, требует ключ API и не входит в CI из-за стоимости.

Скрипт запускается вручную, чтобы: (a) выбрать модель и (b) получить численные
результаты для экспериментальной главы. Требуются переменные ``LLM_API_KEY`` и
``LLM_MODEL``

    uv run --env-file .env python -m scripts.llm_benchmark

Используются два двуязычных набора RU/EN, согласно

- **round-trip**: простые канонические стратегии с эталонной формулой. Каждый
  перевод автоматически проверяется по эквивалентности сигналов: сгенерированная
  и эталонная формулы вычисляются на одних и тех же синтетических данных, после
  чего сравниваются их сигналы (корреляция ≈ 1). Поэтому другая, но эквивалентная
  формула тоже считается успешной.
- **beginner**: открытые запросы без единственного правильного ответа. Они выводятся
  вместе с формулой, чтобы студент мог вручную оценить соответствие исходному
  описанию.

Скрипт также генерирует примеры кратких описаний для проверки: смысл альфа-фактора
и метрики бэктеста, на русском и английском. У этих текстов нет эталонного ответа,
поэтому они просматриваются вручную, а не оцениваются автоматически.

NL→DSL оценивается как набор результатов, а не как простое pass/fail: валидность
с первой попытки, восстановление после повторной попытки, эквивалентность round-trip,
а также расход токенов и стоимость.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from backend.api.config import get_settings
from backend.data.market_data import MarketData
from backend.dsl import compile_formula
from backend.evaluator import evaluate
from backend.llm.client import LlmClient
from backend.llm.errors import LlmRequestError
from backend.llm.summaries import summarize_alpha, summarize_metrics
from backend.llm.translator import Translation, TranslationError, translate
from backend.types import Field


@dataclass(frozen=True)
class RoundTripCase:
    lang: str
    nl: str
    reference: str


@dataclass(frozen=True)
class BeginnerCase:
    lang: str
    nl: str


# Простые канонические стратегии: у каждой есть один ожидаемый сигнал, поэтому
# проверка round-trip на эквивалентность имеет смысл. Набор смешанный: RU/EN.
ROUND_TRIP: tuple[RoundTripCase, ...] = (
    RoundTripCase("en", "rank stocks by their 1-day price change", "rank(close - delay(close, 1))"),
    RoundTripCase(
        "ru", "ранжируй акции по изменению цены за последний день", "rank(close - delay(close, 1))"
    ),
    RoundTripCase(
        "en", "buy the biggest losers over the past 5 days", "rank(delay(close, 5) - close)"
    ),
    RoundTripCase(
        "ru",
        "ставка на отскок: ранжируй по падению цены за 10 дней",
        "rank(delay(close, 10) - close)",
    ),
    RoundTripCase(
        "en", "rank stocks by the 20-day volatility of their returns", "rank(stddev(returns, 20))"
    ),
    RoundTripCase(
        "ru", "сделай доходность нейтральной по секторам", "indneutralize(returns, IndClass.sector)"
    ),
    RoundTripCase(
        "en",
        "go against names whose price and volume move together over 5 days",
        "-1 * rank(correlation(close, volume, 5))",
    ),
    RoundTripCase(
        "ru",
        "ранжируй по силе тренда: рост цены за 20 дней",
        "rank(close - delay(close, 20))",
    ),
)

# Примеры формул и метрик для генерации кратких описаний и ручного просмотра.
# Автоматически не оцениваются.
_SUMMARY_FORMULAS: tuple[str, ...] = (
    "rank(close - delay(close, 1))",
    "-1 * rank(correlation(close, volume, 5))",
)
_SUMMARY_METRICS: dict[str, float] = {
    "total_return": 0.45,
    "ann_return": 0.12,
    "ann_volatility": 0.28,
    "sharpe": 0.42,
    "max_drawdown": -0.35,
    "avg_turnover": 0.15,
    "total_cost": 12000.0,
}


# Открытые реалистичные запросы для начинающих: единственного правильного ответа нет,
# поэтому оценка выполняется вручную.
BEGINNER: tuple[BeginnerCase, ...] = (
    BeginnerCase("en", "buy cheap stocks that are going up"),
    BeginnerCase("ru", "купи дешёвые акции, которые растут"),
    BeginnerCase("en", "short the most volatile names"),
    BeginnerCase("ru", "продай самые волатильные бумаги"),
    BeginnerCase("en", "follow the trend over the last month"),
    BeginnerCase("ru", "следуй за трендом за последний месяц"),
)


def _synthetic_md(n_days: int = 160, n_tickers: int = 20) -> MarketData:
    """Детерминированные синтетические рыночные данные.

    Строк достаточно для окон примерно до 20 дней. Эквивалентность не зависит
    от конкретных данных: две эквивалентные формулы совпадают на любых данных.
    Поэтому синтетических данных достаточно, и брокерский токен не нужен.
    Мультипликативное случайное блуждание сохраняет цены положительными, что
    важно для логарифмов и отношений.
    """
    rng = np.random.default_rng(0)
    idx = pd.bdate_range("2021-01-04", periods=n_days)
    tickers = tuple(f"S{i:02d}" for i in range(n_tickers))
    close = 100.0 * np.exp(np.cumsum(rng.normal(0.0, 0.01, (n_days, n_tickers)), axis=0))
    sectors = tuple(
        ("financial", "energy", "it", "materials", "consumer")[i % 5] for i in range(n_tickers)
    )
    return MarketData(
        timestamps=idx,
        tickers=tickers,
        figis=tuple(f"FIGI_{t}" for t in tickers),
        sectors=sectors,
        issue_sizes=tuple(1_000_000 for _ in range(n_tickers)),
        lot_sizes=tuple(1 for _ in range(n_tickers)),
        open=close * 0.99,
        high=close * 1.02,
        low=close * 0.98,
        close=close,
        volume=rng.uniform(1_000.0, 5_000.0, (n_days, n_tickers)),
    )


def _signal(formula: str, md: MarketData) -> Field:
    return evaluate(compile_formula(formula), md)


def signals_equivalent(
    formula_a: str, formula_b: str, md: MarketData, *, threshold: float = 0.999
) -> bool:
    """Возвращает True, если две формулы дают одинаковый сигнал на ``md``.

    Сравнение выполняется по ячейкам, где оба значения конечны; строки периода
    прогрева обычно содержат NaN. Положительное монотонно-линейное масштабирование
    считается эквивалентным, потому что слой портфеля его нормализует. Смена знака
    не считается эквивалентной, так как это противоположная стратегия.
    """
    a = _signal(formula_a, md).ravel()
    b = _signal(formula_b, md).ravel()
    mask = np.isfinite(a) & np.isfinite(b)
    if int(mask.sum()) < 3:
        return False
    x, y = a[mask], b[mask]
    if float(np.std(x)) == 0.0 or float(np.std(y)) == 0.0:
        return bool(np.allclose(x, y))
    return float(np.corrcoef(x, y)[0, 1]) >= threshold


@dataclass
class _Totals:
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cost_usd: float | None = None

    def add(self, tr: Translation) -> None:
        self.prompt_tokens += tr.usage.prompt_tokens
        self.completion_tokens += tr.usage.completion_tokens
        if tr.usage.cost_usd is not None:
            self.cost_usd = (self.cost_usd or 0.0) + tr.usage.cost_usd


def _run_round_trip(client: LlmClient, md: MarketData, max_repairs: int, totals: _Totals) -> None:
    print("== Round-trip set (auto-checked by signal equivalence) ==")
    first_try = valid = equivalent = 0
    for case in ROUND_TRIP:
        try:
            tr = translate(client, case.nl, max_repairs=max_repairs)
        except TranslationError as exc:
            print(f"[{case.lang}] FAIL  {case.nl!r} — no valid formula ({exc.attempts} attempts)")
            continue
        totals.add(tr)
        valid += 1
        first_try += tr.attempts == 1
        eq = signals_equivalent(tr.formula, case.reference, md)
        equivalent += eq
        print(
            f"[{case.lang}] {'OK  ' if eq else 'DIFF'}  {case.nl!r}\n"
            f"      -> {tr.formula}   (ref: {case.reference}, attempts={tr.attempts})"
        )
    n = len(ROUND_TRIP)
    print(
        f"  round-trip: {valid}/{n} valid, {first_try}/{n} first-try, "
        f"{equivalent}/{valid or 1} of valid match the reference signal\n"
    )


def _run_beginner(client: LlmClient, max_repairs: int, totals: _Totals) -> None:
    print("== Beginner set (translate + validate; grade faithfulness by hand) ==")
    valid = 0
    for case in BEGINNER:
        try:
            tr = translate(client, case.nl, max_repairs=max_repairs)
        except TranslationError as exc:
            print(f"[{case.lang}] INVALID  {case.nl!r} ({exc.attempts} attempts)")
            continue
        totals.add(tr)
        valid += 1
        print(
            f"[{case.lang}] valid  {case.nl!r}\n"
            f"      -> {tr.formula}   (type {tr.dsl_type}, attempts={tr.attempts})"
        )
    print(f"  beginner: {valid}/{len(BEGINNER)} valid (grade these by hand)\n")


def _run_summaries(client: LlmClient) -> None:
    """Генерирует два AI-описания, RU и EN, для ручной проверки.
    Автоматическая оценка не выполняется: эталонного ответа нет. Тексты нужно
    прочитать и оценить по соответствию исходным данным, а также по тону:
    объяснение без инвестиционной рекомендации.
    """
    print("== Summaries (generated for inspection — not auto-scored) ==")
    for formula in _SUMMARY_FORMULAS:
        print(f"  alpha intent — {formula}")
        for lang in ("ru", "en"):
            print(f"    [{lang}] {summarize_alpha(client, formula, lang)}")
    print(f"  backtest metrics — {_SUMMARY_METRICS}")
    for lang in ("ru", "en"):
        print(f"    [{lang}] {summarize_metrics(client, _SUMMARY_METRICS, lang, kind='backtest')}")
    print()


def main() -> int:
    settings = get_settings()
    client = LlmClient.from_settings(settings)
    if not client.configured:
        print("LLM is not configured. Set LLM_API_KEY and LLM_MODEL and rerun.")
        return 1
    md = _synthetic_md()
    totals = _Totals()
    print(f"Model: {settings.llm_model}   Base URL: {settings.llm_base_url}\n")
    try:
        _run_round_trip(client, md, settings.llm_translate_max_repairs, totals)
        _run_beginner(client, settings.llm_translate_max_repairs, totals)
        _run_summaries(client)
    except LlmRequestError as exc:
        print(f"LLM provider request failed: {exc}")
        return 1
    cost = "n/a" if totals.cost_usd is None else f"${totals.cost_usd:.4f}"
    print(
        f"Translation tokens: {totals.prompt_tokens} prompt + {totals.completion_tokens} "
        f"completion. Provider-reported cost (translation only): {cost}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
