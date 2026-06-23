"""Заполняет каталог демонстрационных расширений (``stats`` / ``indicators`` / ``altdata``).

Скрипт устанавливает три эталонные библиотеки, по одной на каждый уровень, от имени
существующей учетной записи. Библиотеки создаются как общие, поэтому любой пользователь
может ссылаться на них в виде ``<owner>::<lib>::<member>``:

    uv run python -m scripts.seed_demo_plugins alice

Перед вставкой каждая библиотека полностью проверяется: манифест разбирается, тела
псевдонимов проходят проверку типов, а наличие точек входа Python подтверждается.
Библиотеки сохраняются независимо от текущего уровня расширений в развертывании:
уровень по-прежнему ограничивает использование. Поэтому в экземпляре уровня
``aliases`` можно вызывать только ``stats`` до тех пор, пока оператор не повысит
уровень.
"""

from __future__ import annotations

import argparse
import sys

from sqlalchemy import select

from backend.api.db import SessionLocal
from backend.api.models.library import Library
from backend.api.models.user import User
from backend.plugins import Manifest, PluginTier, load_library
from backend.plugins.demo import DEMO_LIBRARIES


def seed(username: str) -> int:
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.username == username.lower()))
        if user is None:
            print(f"no such user {username!r}; create one with backend.cli first", file=sys.stderr)
            return 1
        for demo in DEMO_LIBRARIES:
            manifest = Manifest.from_dict(demo.manifest)
            load_library(user.username, manifest, demo.payload, PluginTier.DATA)  # полная проверка
            if db.scalar(
                select(Library).where(
                    Library.owner_user_id == user.id, Library.name == manifest.name
                )
            ):
                print(f"  skip {manifest.name!r} (already installed)")
                continue
            db.add(
                Library(
                    owner_user_id=user.id,
                    name=manifest.name,
                    kind=manifest.kind.value,
                    visibility="shared",
                    version=manifest.version,
                    description=manifest.description,
                    manifest=demo.manifest,
                    payload=demo.payload,
                )
            )
            print(f"  installed {user.username}::{manifest.name} ({manifest.kind.value})")
        db.commit()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Seed the demo plugin catalog.")
    parser.add_argument("username", help="the account that will own the (shared) demo libraries")
    args = parser.parse_args(argv)
    return seed(args.username)


if __name__ == "__main__":
    sys.exit(main())
