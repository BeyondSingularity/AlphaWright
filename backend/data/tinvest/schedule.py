"""Проверка торгового календаря: открыт ли MOEX в указанный день.

Cron runner для live forward-test запускается по системному времени и сам по себе
не знает о выходных и праздничных днях MOEX. Перед торговлей он спрашивает брокера:
это авторитетный источник расписания, в отличие от жестко заданного календаря,
который со временем устареет. Если запрос выполнить нельзя или нужный день не найден,
возвращается **False**. Это fail safe-поведение: лучше не торговать, чем торговать
без надежного подтверждения.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

from t_tech.invest.grpc.instruments import TradingSchedulesRequest

from backend.data.tinvest._common import MSK
from backend.data.tinvest.client import TinvestClient

#: Идентификатор биржи MOEX для запроса расписания
MOEX = "MOEX"


def _msk_date(moment: datetime) -> date:
    """Возвращает календарную дату MOEX для timestamp из SDK; UTC-naive считается UTC."""
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)
    return moment.astimezone(MSK).date()


class ScheduleClient:
    """Запрашивает у брокера, является ли указанный день торговым на MOEX."""

    def __init__(self, client: TinvestClient) -> None:
        self._client = client

    def is_trading_day(self, day: date) -> bool:
        # `from` не должен быть раньше текущей даты брокера: полночь по Москве в UTC
        # относится к предыдущему дню и отклоняется с INVALID_ARGUMENT 30003.
        # Поэтому запрашиваем расписание от текущего момента на короткий интервал
        # и ищем `day` в ответе. Метод вызывается только для сегодняшней даты.
        now = datetime.now(MSK)
        request = TradingSchedulesRequest(exchange=MOEX, from_=now, to=now + timedelta(days=2))
        with self._client.connect() as services:
            response = services.instruments.trading_schedules(request)
        for schedule in response.exchanges:
            for trading_day in schedule.days:
                if _msk_date(trading_day.date) == day:
                    return bool(trading_day.is_trading_day)
        return False
