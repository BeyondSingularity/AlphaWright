"""CRUD для библиотек плагинов.

При создании библиотека сначала проходит проверку: валидируется манифест,
тела alias-выражений и точки входа Python. Если библиотека некорректна, она не
сохраняется в таблицу. Ошибка ``PluginManifestError`` передаётся общему
обработчику приложения и возвращается как ``422`` с указанием позиции ошибки.

Уровень поддержки плагинов ограничивает создание библиотек по типу: alias-библиотеки
доступны на любом сервере с включёнными плагинами, а operator/data-библиотеки —
только на закрытом сервере с уровнем, разрешающим выполнение кода. Попытка создать
тип библиотеки, запрещённый текущим уровнем, возвращает ``403``.

Видимость библиотеки, ``private`` или ``shared``, управляет доступом отдельно от
уровня плагинов. Библиотека с видимостью ``shared`` может использоваться любым
пользователем по имени вида ``owner::lib::member``.
"""

from __future__ import annotations

from typing import cast

from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy import or_, select

from backend.api.config import get_settings
from backend.api.deps import CurrentUser, DbSession
from backend.api.models.library import Library
from backend.api.models.user import User
from backend.api.schemas.library import (
    LibraryCreate,
    LibraryDetail,
    LibraryOut,
    Visibility,
    VisibilityUpdate,
)
from backend.plugins import Manifest, PluginTier, load_library, tier_allows

router = APIRouter(prefix="/libraries", tags=["libraries"])


@router.post("", response_model=LibraryOut, status_code=status.HTTP_201_CREATED)
def create_library(payload: LibraryCreate, user: CurrentUser, db: DbSession) -> LibraryOut:
    """Проверяет и сохраняет библиотеку плагинов, принадлежащую текущему пользователю."""
    tier = get_settings().plugins
    if tier is PluginTier.OFF:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Plugins are disabled on this server.")

    manifest = Manifest.from_dict(payload.manifest)
    if not tier_allows(tier, manifest.kind):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            f"{manifest.kind.value} plugins are disabled on this server (tier={tier.value}).",
        )
    load_library(user.username, manifest, payload.payload, tier)

    if db.scalar(
        select(Library).where(Library.owner_user_id == user.id, Library.name == manifest.name)
    ):
        raise HTTPException(
            status.HTTP_409_CONFLICT, f"You already have a library {manifest.name!r}."
        )

    library = Library(
        owner_user_id=user.id,
        name=manifest.name,
        kind=manifest.kind.value,
        visibility=payload.visibility,
        version=manifest.version,
        description=manifest.description,
        manifest=payload.manifest,
        payload=payload.payload,
    )
    db.add(library)
    db.commit()
    db.refresh(library)
    return _out(library, user.username)


@router.get("", response_model=list[LibraryOut])
def list_libraries(user: CurrentUser, db: DbSession) -> list[LibraryOut]:
    """Возвращает библиотеки, доступные текущему пользователю"""
    rows = db.execute(
        select(Library, User.username)
        .join(User, Library.owner_user_id == User.id)
        .where(or_(Library.owner_user_id == user.id, Library.visibility == "shared"))
        .order_by(Library.created_at.desc())
    ).all()
    return [_out(lib, owner) for lib, owner in rows]


@router.get("/{library_id}", response_model=LibraryDetail)
def get_library(library_id: int, user: CurrentUser, db: DbSession) -> LibraryDetail:
    """Возвращает собственную или shared-библиотеку вместе с её манифестом и содержимым."""
    library, owner = _accessible(db, user, library_id)
    return LibraryDetail(
        **_out(library, owner).model_dump(),
        manifest=library.manifest,
        payload=library.payload,
    )


@router.patch("/{library_id}", response_model=LibraryOut)
def set_visibility(
    library_id: int, payload: VisibilityUpdate, user: CurrentUser, db: DbSession
) -> LibraryOut:
    """Изменяет видимость библиотеки; доступно только владельцу."""
    library = _owned(db, user, library_id)
    library.visibility = payload.visibility
    db.commit()
    db.refresh(library)
    return _out(library, user.username)


@router.delete("/{library_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_library(library_id: int, user: CurrentUser, db: DbSession) -> Response:
    """Удаляет одну из библиотек текущего пользователя."""
    db.delete(_owned(db, user, library_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _owned(db: DbSession, user: User, library_id: int) -> Library:
    library = db.get(Library, library_id)
    if library is None or library.owner_user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Library not found")
    return library


def _accessible(db: DbSession, user: User, library_id: int) -> tuple[Library, str]:
    library = db.get(Library, library_id)
    if library is None or (library.owner_user_id != user.id and library.visibility != "shared"):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Library not found")
    owner = db.get(User, library.owner_user_id)
    return library, (owner.username if owner is not None else "")


def _out(library: Library, owner_username: str) -> LibraryOut:
    members = [
        str(m.get("name", "")).lower()
        for m in library.manifest.get("members", [])
        if isinstance(m, dict)
    ]
    return LibraryOut(
        id=library.id,
        owner=owner_username,
        name=library.name,
        kind=library.kind,
        visibility=cast(Visibility, library.visibility),
        version=library.version,
        description=library.description,
        members=members,
        created_at=library.created_at,
        updated_at=library.updated_at,
    )
