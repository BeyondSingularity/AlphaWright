"""CLI оператора: управление учетными записями в закрытом экземпляре системы.

Когда включен уровень расширений с выполнением кода, публичная регистрация закрыта
согласно инварианту безопасности. Поэтому оператор выдает учетные записи вручную:

    uv run python -m backend.cli create-user alice alice@example.com
    uv run python -m backend.cli disable-user alice      # мягкое отключение
    uv run python -m backend.cli enable-user alice
    uv run python -m backend.cli delete-user alice       # полное удаление учетной записи
    uv run python -m backend.cli list-users

``disable`` — мягкое отключение: учетная запись не может пройти аутентификацию,
но ее строки в базе и общие библиотеки, от которых зависят другие пользователи,
сохраняются. ``delete`` — полное удаление с каскадным удалением собственных
альфа-факторов, бэктестов и библиотек пользователя.
"""

from __future__ import annotations

import argparse
import getpass
import os
import sys
from datetime import datetime

from sqlalchemy import or_, select

from backend.api.db import SessionLocal
from backend.api.models.forward import ForwardTest
from backend.api.models.user import User
from backend.api.security import decrypt_token, hash_password
from backend.data.archive_download import warm_archive
from backend.data.cache import DataCache
from backend.data.market_data import MarketDataLoader
from backend.data.minute_archive import MinuteArchive
from backend.data.tinvest._common import MSK
from backend.data.tinvest.candles import CandlesClient
from backend.data.tinvest.client import TOKEN_ENV_VAR, TinvestClient, TinvestConfig
from backend.data.tinvest.instruments import InstrumentInfo, InstrumentsClient
from backend.data.tinvest.sandbox import SandboxClient
from backend.data.tinvest.schedule import ScheduleClient
from backend.data.universe import resolve_universe
from backend.forward.runner import run_due_forward_tests


def _create(args: argparse.Namespace) -> int:
    username = args.username.lower()
    if not username.isidentifier():
        print(f"username {username!r} must be an identifier (letters, digits, _)", file=sys.stderr)
        return 2
    password = args.password or getpass.getpass("Password: ")
    if not 8 <= len(password) <= 128:  # соответствует ограничениям UserCreate
        print("password must be 8–128 characters", file=sys.stderr)
        return 2
    with SessionLocal() as db:
        if db.scalar(select(User).where(or_(User.username == username, User.email == args.email))):
            print("a user with that username or email already exists", file=sys.stderr)
            return 1
        db.add(User(username=username, email=args.email, hashed_password=hash_password(password)))
        db.commit()
    print(f"created user {username!r} <{args.email}>")
    return 0


def _set_disabled(username: str, disabled: bool) -> int:
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.username == username.lower()))
        if user is None:
            print(f"no such user {username!r}", file=sys.stderr)
            return 1
        user.disabled = disabled
        db.commit()
    print(f"{'disabled' if disabled else 'enabled'} user {username!r}")
    return 0


def _delete(args: argparse.Namespace) -> int:
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.username == args.username.lower()))
        if user is None:
            print(f"no such user {args.username!r}", file=sys.stderr)
            return 1
        db.delete(user)
        db.commit()
    print(f"deleted user {args.username!r} (and their alphas, backtests, libraries)")
    return 0


def _list(args: argparse.Namespace) -> int:
    with SessionLocal() as db:
        users = db.scalars(select(User).order_by(User.created_at)).all()
    for user in users:
        flag = " [disabled]" if user.disabled else ""
        print(f"{user.id:>4}  {user.username:<20} {user.email}{flag}")
    return 0


def _run_forward(_args: argparse.Namespace) -> int:
    """Точка входа для cron: запускает все forward-тесты, назначенные на сегодня.

    Функция идемпотентна. Она может вызываться несколько раз утром; повторные
    запуски ничего не меняют благодаря проверке даты в runner. Если системная
    переменная ``TINVEST_TOKEN`` не задана, проверять торговый день нечем, поэтому
    запуск корректно пропускается без ошибки. Постоянный cron в развертывании без
    forward-тестирования должен быть тихой пустой операцией, а не ежедневным сбоем.
    """
    if not os.environ.get(TOKEN_ENV_VAR):
        print(f"{TOKEN_ENV_VAR} not set; skipping forward run")
        return 0
    today = datetime.now(MSK).date()
    schedule = ScheduleClient(
        TinvestClient.from_env()
    )  # системный токен для проверки торгового дня

    with SessionLocal() as db:

        def build_clients(test: ForwardTest) -> tuple[MarketDataLoader, SandboxClient]:
            user = db.get(User, test.user_id)
            if user is None or user.tinvest_token_encrypted is None:
                raise RuntimeError("user has no T-Invest token")
            if user.sandbox_token_encrypted is None:
                raise RuntimeError("user has no sandbox token")
            cache = DataCache()
            data_client = TinvestClient(
                TinvestConfig(token=decrypt_token(user.tinvest_token_encrypted))
            )
            loader = MarketDataLoader(
                InstrumentsClient(data_client, cache=cache), CandlesClient(data_client, cache=cache)
            )
            sandbox = SandboxClient(
                TinvestClient(TinvestConfig(token=decrypt_token(user.sandbox_token_encrypted)))
            )
            return loader, sandbox

        outcomes = run_due_forward_tests(
            db, today=today, schedule=schedule, build_clients=build_clients
        )

    ok = sum(1 for o in outcomes if o.status == "ok")
    print(f"forward run {today}: {ok}/{len(outcomes)} ok")
    for outcome in outcomes:
        if outcome.status != "ok":
            print(f"  test {outcome.test_id}: {outcome.detail}", file=sys.stderr)
    return 0


def _warm_replay_cache(args: argparse.Namespace) -> int:
    """Скачивает и подготавливает минутный архив для replay: short-enabled бумаги и top-50."""
    token = os.environ.get(TOKEN_ENV_VAR)
    if not token:
        print(
            f"set {TOKEN_ENV_VAR} (a read-only T-Invest token) to warm the cache", file=sys.stderr
        )
        return 2
    year_now = datetime.now(MSK).year
    years = args.years or list(range(year_now - 5, year_now + 1))
    cache = DataCache()
    shares = InstrumentsClient(TinvestClient(TinvestConfig(token=token)), cache=cache).moex_shares()
    top50 = set(resolve_universe("top50_moex").tickers)
    wanted = {s.ticker for s in shares if s.short_enabled} | top50
    infos = [s for s in shares if s.ticker in wanted]
    total = len(infos)
    done = 0

    def progress(info: InstrumentInfo) -> None:
        nonlocal done
        done += 1
        print(f"[{done}/{total}] {info.ticker}")

    extra = sum(1 for s in infos if not s.short_enabled)
    print(
        f"warming {total} shares ({extra} non-shortable top-50 names included) "
        f"over {years[0]}–{years[-1]} into the replay cache …"
    )
    warm_archive(infos, years, token, MinuteArchive(cache), on_progress=progress)
    print("done")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="backend.cli", description="Operator account management.")
    sub = parser.add_subparsers(dest="command", required=True)

    create = sub.add_parser("create-user", help="create an account")
    create.add_argument("username")
    create.add_argument("email")
    create.add_argument("--password", help="password (prompted if omitted)")
    create.set_defaults(func=_create)

    disable = sub.add_parser("disable-user", help="soft-disable an account")
    disable.add_argument("username")
    disable.set_defaults(func=lambda a: _set_disabled(a.username, True))

    enable = sub.add_parser("enable-user", help="re-enable a disabled account")
    enable.add_argument("username")
    enable.set_defaults(func=lambda a: _set_disabled(a.username, False))

    delete = sub.add_parser("delete-user", help="hard-delete an account")
    delete.add_argument("username")
    delete.set_defaults(func=_delete)

    list_users = sub.add_parser("list-users", help="list accounts")
    list_users.set_defaults(func=_list)

    run_forward = sub.add_parser("run-forward", help="run due forward-tests (cron entrypoint)")
    run_forward.set_defaults(func=_run_forward)

    warm = sub.add_parser(
        "warm-replay-cache", help="download the replay minute archive (short-enabled + top-50)"
    )
    warm.add_argument(
        "--years", nargs="+", type=int, default=None, help="years to fetch (default: last 6)"
    )
    warm.set_defaults(func=_warm_replay_cache)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    result: int = args.func(args)
    return result


if __name__ == "__main__":
    sys.exit(main())
