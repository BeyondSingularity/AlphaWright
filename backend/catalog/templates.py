"""Отобранные шаблонные alpha, которые отображаются в каталоге.

Начинающий пользователь просматривает эти шаблоны, читает понятное описание
торговой идеи, а не пересказ формулы, и может одним нажатием загрузить шаблон
в редактор. Это заранее подготовленные пояснения без обращения к внешним ключам
и генерации: тексты написаны вручную, а не создаются моделью. Каталог содержит
небольшой набор формул с одной основной идеей в пяти категориях. Часть формул
адаптирована из работы Kakushadze (2015) "101 Formulaic Alphas" и упрощена для
читаемости; остальные написаны вручную. Шаблоны выбраны за понятность, различие
идей и покрытие категорий, а не за доходность: качество стратегий отдельно и
честно исследуется в экспериментальной главе.

Тесты из ``tests/catalog/`` компилируют каждую формулу и проверяют, что она
возвращает сигнал типа Field. Поэтому опечатка не может привести к появлению
неработающего шаблона в поставке. Русский текст здесь является пользовательским
текстом интерфейса для начинающих, поскольку приложение по умолчанию русскоязычное,
а не внутренней проектной документацией.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Template:
    """Одна запись каталога: стабильный идентификатор, категория, формула и двуязычный текст."""

    slug: str
    category: str
    formula: str
    name_en: str
    name_ru: str
    description_en: str
    description_ru: str


# Категории для группировки в интерфейсе каталога: momentum, trend,
# mean_reversion, volatility, volume. У записей, адаптированных из
# Kakushadze (2015), указан номер формулы из исходного корпуса.
CATALOG: tuple[Template, ...] = (
    # --- momentum: ранжирование по недавнему изменению цены ---------------------
    Template(
        slug="five-day-momentum",
        category="momentum",
        formula="rank(close / delay(close, 5) - 1)",
        name_en="5-day momentum",
        name_ru="Моментум за 5 дней",
        description_en=(
            "Buys the stocks that rose the most in percent over the past trading week and "
            "shorts the laggards, betting recent winners keep their lead."
        ),
        description_ru=(
            "Покупает бумаги, сильнее других выросшие в процентах за последнюю торговую "
            "неделю, и шортит отстающих — расчёт, что недавние лидеры удержат разгон."
        ),
    ),
    Template(
        slug="month-return",
        category="momentum",
        formula="rank(close / delay(close, 20) - 1)",
        name_en="1-month momentum",
        name_ru="Моментум за месяц",
        description_en=(
            "The same momentum idea over a month: long the strongest performers of the "
            "last ~20 days, short the weakest."
        ),
        description_ru=(
            "Та же идея моментума, но на горизонте месяца: лонг бумаг с наибольшей "
            "доходностью за ~20 дней, шорт — самых слабых."
        ),
    ),
    Template(
        slug="close-strength",  # Kakushadze (2015) #101
        category="momentum",
        formula="(close - open) / (high - low + .001)",
        name_en="Closing strength",
        name_ru="Сила закрытия",
        description_en=(
            "Longs stocks that closed near the top of their daily range (a strong finish) "
            "and shorts those that closed near the low."
        ),
        description_ru=(
            "Различает, кто закрылся у верхней границы своего дневного диапазона (сильный "
            "конец дня), а кто у нижней; первых берёт в лонг, вторых — в шорт."
        ),
    ),
    # --- trend: ранжирование по положению цены относительно уровня или направления
    Template(
        slug="above-20-day-average",
        category="trend",
        formula="rank(close / (sum(close, 20) / 20))",
        name_en="Above the 20-day average",
        name_ru="Выше средней за 20 дней",
        description_en=(
            "A classic trend idea: long stocks holding above their 20-day average price "
            "and short those that have slipped below it — price above its own baseline "
            "tends to stay strong."
        ),
        description_ru=(
            "Классическая трендовая идея: лонг бумаг, держащихся выше своей 20-дневной "
            "средней, и шорт просевших ниже неё — цена над своей базой склонна оставаться "
            "сильной."
        ),
    ),
    Template(
        slug="short-term-trend",  # Kakushadze (2015) #10
        category="trend",
        formula=(
            "rank(\n"
            "    (0 < ts_min(delta(close, 1), 4)) ? delta(close, 1)\n"
            "  : (ts_max(delta(close, 1), 4) < 0) ? delta(close, 1)\n"
            "  : -1 * delta(close, 1)\n"
            ")"
        ),
        name_en="Short-term trend",
        name_ru="Краткосрочный тренд",
        description_en=(
            "Follows the recent daily price direction when it has been steady, but flips "
            "when the short streak has been mixed."
        ),
        description_ru=(
            "Когда несколько последних дней цена шла уверенно в одну сторону, продолжает "
            "ставить в том же направлении; если движение было рваным — переворачивает ставку."
        ),
    ),
    # --- mean_reversion: расчет на возврат недавнего экстремума -----------------
    Template(
        slug="one-day-reversal",
        category="mean_reversion",
        formula="-1 * rank(returns)",
        name_en="1-day reversal",
        name_ru="Разворот за день",
        description_en=(
            "Bets on a one-day bounce: long the day's biggest percentage losers and short "
            "its biggest gainers, expecting a sharp move to partly retrace."
        ),
        description_ru=(
            "Ставка на однодневный откат: лонг бумаг, потерявших за день больше всех в "
            "процентах, и шорт дневных лидеров — резкое движение завтра часто частично "
            "отыгрывается назад."
        ),
    ),
    Template(
        slug="intraday-reversal",  # Kakushadze (2015) #33
        category="mean_reversion",
        formula="rank(open / close - 1)",
        name_en="Intraday reversal",
        name_ru="Внутридневной разворот",
        description_en=(
            "Longs stocks that closed well below their open (a weak session) and shorts "
            "those that closed above it, betting on a rebound after a soft day."
        ),
        description_ru=(
            "Берёт в лонг бумаги, закрывшиеся заметно ниже своего открытия (слабая "
            "сессия), и шортит закрывшихся выше — в расчёте на отскок после слабого дня."
        ),
    ),
    Template(
        slug="volume-confirmed-reversal",  # Kakushadze (2015) #12
        category="mean_reversion",
        formula="sign(delta(volume, 1)) * -delta(close, 1)",
        name_en="Volume-confirmed reversal",
        name_ru="Разворот с подтверждением объёмом",
        description_en=(
            "Fades a one-day price move when it came on rising volume, but follows the "
            "move when volume fell."
        ),
        description_ru=(
            "Если дневное движение цены пришло на растущем объёме — играет против него; "
            "если объём падал — за движением."
        ),
    ),
    Template(
        slug="range-position-reversal",  # Kakushadze (2015) #53
        category="mean_reversion",
        formula="-delta(((close - low) - (high - close)) / (close - low), 9)",
        name_en="Range-position reversal",
        name_ru="Разворот позиции в диапазоне",
        description_en=(
            "Tracks where stocks close within their daily range and bets against the "
            "recent change in that position."
        ),
        description_ru=(
            "Смотрит, в какой части дневного диапазона бумага закрывается, и играет против "
            "недавнего сдвига этой позиции: если закрытия поползли к вершине — ждёт отката."
        ),
    ),
    # --- volatility: идеи на основе изменчивости доходностей --------------------
    Template(
        slug="low-volatility",
        category="volatility",
        formula="-1 * rank(stddev(returns, 20))",
        name_en="Low volatility",
        name_ru="Низкая волатильность",
        description_en=(
            "Longs the calmest stocks — those whose daily returns varied least over the "
            "last 20 days — and shorts the most volatile."
        ),
        description_ru=(
            "Держит в лонге самые спокойные бумаги, чья дневная доходность за последние "
            "20 дней колебалась меньше всего, и шортит самые нестабильные."
        ),
    ),
    Template(
        slug="stabilizing-dip",  # Kakushadze (2015) #34
        category="volatility",
        formula=(
            "rank((1 - rank(stddev(returns, 2) / stddev(returns, 5))) "
            "+ (1 - rank(delta(close, 1))))"
        ),
        name_en="Stabilizing dip",
        name_ru="Стабилизирующийся откат",
        description_en=(
            "Looks for stocks whose recent choppiness is settling down and that just "
            "dipped — a calm-down-and-bounce idea."
        ),
        description_ru=(
            "Ищет бумаги, у которых недавняя дёрганность затихает и которые только что "
            "просели, — сценарий «успокоился и оттолкнулся»."
        ),
    ),
    # --- volume: идеи на основе объема и оборота --------------------------------
    Template(
        slug="volume-spike",
        category="volume",
        formula="rank(volume / adv20)",
        name_en="Volume spike",
        name_ru="Всплеск объёма",
        description_en=(
            "Leans toward stocks trading on unusually high volume versus their recent "
            "average, and shorts the quietest — going where attention is concentrating."
        ),
        description_ru=(
            "Тянется к бумагам с необычно высоким объёмом против своего недавнего среднего "
            "и шортит самые тихие — туда, где сейчас сосредоточено внимание рынка."
        ),
    ),
    Template(
        slug="price-volume-divergence",  # Kakushadze (2015) #3
        category="volume",
        formula="-correlation(rank(open), rank(volume), 10)",
        name_en="Price–volume divergence",
        name_ru="Расхождение цены и объёма",
        description_en=(
            "Shorts stocks whose price and volume have moved together lately and longs "
            "those where they pulled apart — fading the crowded co-movement."
        ),
        description_ru=(
            "Шортит бумаги, у которых цена и объём в последние дни двигались синхронно, и "
            "лонгует те, где связь обратная, — игра против перегретого совместного хода."
        ),
    ),
    Template(
        slug="rising-participation",
        category="volume",
        formula="rank(adv5 / adv20)",
        name_en="Rising participation",
        name_ru="Растущая активность",
        description_en=(
            "Longs stocks whose turnover has picked up in recent days versus the past "
            "couple of weeks — a sign of rising interest — and shorts those going quiet."
        ),
        description_ru=(
            "Лонг бумаг, чей оборот за последние дни заметно выше среднего за пару недель "
            "(признак растущего интереса), и шорт тех, где активность угасает."
        ),
    ),
)


def get_catalog() -> tuple[Template, ...]:
    """Возвращает отобранный каталог шаблонов."""
    return CATALOG
