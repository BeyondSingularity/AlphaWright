"""Построение системных инструкций для LLM-компонентов.

Инструкция NL→DSL задает модели описание языка альф: краткую грамматику,
доступные входные данные, операторы, основные семантические ограничения и набор
примеров преобразования описания стратегии в формулу на русском и английском.

Список допустимых входов и операторов генерируется из
:mod:`backend.dsl.signatures`, то есть из тех же таблиц, которые используются
модулем проверки типов. Это исключает расхождение между инструкцией для модели и
фактически поддерживаемым языком. Текстовые пояснения и примеры заданы вручную
как небольшой фиксированный набор; см. DECISIONS, раздел "Phase 7 shape".
Используются только встроенные сигнатуры, без сигнатур плагинов.
"""

from __future__ import annotations

from functools import lru_cache

from backend.dsl.docs import INPUT_DOCS, OPERATOR_DOCS, SPECIAL_FORMS
from backend.dsl.signatures import INPUTS, OPERATORS

# Готовые пары "естественный язык → формула" на двух языках.
# Каждая формула является корректной альфой и проходит проверку типов.
_EXAMPLES: tuple[tuple[str, str], ...] = (
    ("rank stocks by their 1-day price change", "rank(close - delay(close, 1))"),
    ("купи акции, сильнее всего упавшие за 5 дней", "rank(delay(close, 5) - close)"),
    ("stocks whose close is above their 20-day average", "close > sum(close, 20) / 20"),
    ("сделай доходность нейтральной по секторам", "indneutralize(returns, IndClass.sector)"),
    (
        "short names whose price and volume move together over 5 days",
        "-1 * rank(correlation(close, volume, 5))",
    ),
)


def _input_lines() -> str:
    lines = [f"- {name} — {INPUT_DOCS[name].meaning.en}" for name in INPUTS]
    lines.extend(f"- {form.form} — {form.meaning.en}" for form in SPECIAL_FORMS)
    return "\n".join(lines)


def _operator_lines() -> str:
    return "\n".join(
        f"- {name} ({OPERATORS[name].arity_label()} arg(s)) — {OPERATOR_DOCS[name].meaning.en}"
        for name in sorted(OPERATORS)
    )


def _examples_block() -> str:
    return "\n\n".join(f"Input: {nl}\nFormula: {dsl}" for nl, dsl in _EXAMPLES)


@lru_cache
def build_translate_system_prompt() -> str:
    """The NL→DSL system prompt (deterministic; cached since it has no inputs)."""
    return f"""You translate a natural-language description of a stock trading strategy \
into a single formula in a small domain-specific language (DSL). The formula computes a \
signal across many stocks over time; downstream code turns it into portfolio weights.

Grammar (precedence loosest to tightest; names are case-insensitive):
  ternary:     cond ? a : b        — cond must be a comparison/boolean
  logical:     ||  &&              — operands must be boolean
  comparison:  <  >  <=  >=  ==  != — yield 0/1; do NOT chain (a < b < c is invalid)
  additive:    +  -
  multiply:    *  /
  unary:       + -
  power:       ^                   — right-associative
  call:        name(arg, arg, ...)
  atoms:       numbers, (expr), advN, IndClass.<level>, the input names below

Inputs (each is a value per stock over time unless noted):
{_input_lines()}

Operators:
{_operator_lines()}

Semantics you must respect:
- rank and ts_rank return a percentile in (0, 1].
- Window arguments (the d in delay(x, d), sum(x, d), correlation(x, y, d), ...) MUST be \
positive integer constants, never expressions.
- A comparison yields 0/1 and may be used in arithmetic, e.g. (close < open) * -1.
- A ternary's condition must be a comparison/boolean, e.g. (adv20 < volume) ? a : b. \
Writing close ? a : b is INVALID (close is not boolean).
- Use ONLY the inputs and operators listed above. There are no variables, no assignments, \
and no other functions.

Examples:
{_examples_block()}

Reply with ONLY the formula — a single line, with no explanation, no markdown, and no backticks."""


# Locale code → the language name used in the prompt instruction.
_LANGUAGE_NAMES: dict[str, str] = {"ru": "Russian", "en": "English"}


def _language_name(lang: str) -> str:
    return _LANGUAGE_NAMES.get(lang, "English")


def _dsl_legend() -> str:
    """The inputs + operators reference, so the model can read a formula correctly."""
    return f"Inputs:\n{_input_lines()}\n\nOperators:\n{_operator_lines()}"


@lru_cache
def build_alpha_summary_system(lang: str) -> str:
    """System prompt for the alpha intent-summary (labeled, secondary, explain-only)."""
    language = _language_name(lang)
    return f"""You explain stock trading-strategy formulas to non-experts in plain {language}.

The formula is written in a small DSL; here is what its inputs and operators mean:

{_dsl_legend()}

Given a formula, describe in 2–3 short sentences the trading idea it expresses — what it \
tends to buy or sell, and the intuition behind it — in plain {language} a beginner can follow.

Rules:
- EXPLAIN only. Do NOT give financial advice or judge whether the strategy is good.
- Do NOT mention code, syntax, operator names, or the DSL itself.
- Write only the explanation, in {language}. No preamble."""


_RESULT_KINDS: dict[str, str] = {
    "backtest": "an idealized historical back-test (it trades in continuous fractional weights "
    "and ignores whole-lot rounding and cash balances, charging only modeled fees)",
    "replay": "a more realistic historical simulation than a back-test — it buys and sells in "
    "whole lots, holds a real cash balance, and pays the broker's commission",
}


@lru_cache
def build_metrics_summary_system(lang: str, kind: str) -> str:
    """System prompt for a result-metrics summary (explain-not-advise + past≠future).

    ``kind`` (``"backtest"`` / ``"replay"``) selects the realism-ladder framing only; the
    metric set and the explanation it asks for are identical for both."""
    language = _language_name(lang)
    rung = _RESULT_KINDS[kind]
    return f"""You explain trading-strategy results to non-experts in plain {language}.

You are given the summary metrics of {rung}. Explain in 3–5 short sentences \
what they mean and how they relate — for example, what a Sharpe ratio of that size implies \
about risk-adjusted return, how much turnover and fees ate into the result, and what the \
drawdown would have meant for someone holding the strategy.

Rules:
- EXPLAIN, do NOT advise. Never recommend trading the strategy or judge it as good or bad to \
invest in.
- State that past performance does not predict future results.
- Write only the explanation, in {language}. No preamble."""
