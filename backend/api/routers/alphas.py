"""CRUD для альф и проверка формул. Все эндпоинты работают в рамках текущего пользователя.

При создании или обновлении альфы формула сначала проверяется через
``compile_formula`` и только после этого сохраняется. Благодаря этому в таблицу
не попадают формулы, которые нельзя скомпилировать. Ошибка ``DslError`` из этой
проверки передаётся общему обработчику приложения, который возвращает ``422``
с указанием позиции ошибки.

"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy import select

from backend.api.deps import CurrentUser, DbSession, LlmClientDep, PluginScope
from backend.api.models.alpha import Alpha
from backend.api.models.user import User
from backend.api.schemas.alpha import (
    AlphaCreate,
    AlphaOut,
    AlphaUpdate,
    ValidateRequest,
    ValidateResult,
)
from backend.api.schemas.llm import SummaryResult
from backend.dsl import compile_formula, type_of
from backend.llm.summaries import summarize_alpha

router = APIRouter(prefix="/alphas", tags=["alphas"])


def _owned(db: DbSession, user: User, alpha_id: int) -> Alpha:
    """Возвращает альфу, принадлежащую ``user``, или ``404``.
    Возвращается именно ``404``, а не ``403``, чтобы не раскрывать существование
    идентификаторов, принадлежащих другим пользователям.
    """
    alpha = db.get(Alpha, alpha_id)
    if alpha is None or alpha.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Alpha not found")
    return alpha


@router.post("/validate", response_model=ValidateResult)
def validate(payload: ValidateRequest, user: CurrentUser, scope: PluginScope) -> ValidateResult:
    """Разбирает формулу и проверяет её тип без сохранения.
    Возвращает выведенный тип формулы. Если формула некорректна или не проходит
    проверку типов, общий обработчик вернёт ``422`` с указанием позиции ошибки.
    Ссылки на плагины разрешаются с учётом библиотек, доступных текущему пользователю.
    """
    return ValidateResult(formula=payload.formula, type=str(type_of(payload.formula, scope)))


@router.post("", response_model=AlphaOut, status_code=status.HTTP_201_CREATED)
def create_alpha(
    payload: AlphaCreate, user: CurrentUser, db: DbSession, scope: PluginScope
) -> Alpha:
    """Сохраняет новую альфу после проверки её формулы."""
    compile_formula(payload.formula, scope)
    alpha = Alpha(
        user_id=user.id,
        name=payload.name,
        formula=payload.formula,
        description=payload.description,
    )
    db.add(alpha)
    db.commit()
    db.refresh(alpha)
    return alpha


@router.get("", response_model=list[AlphaOut])
def list_alphas(user: CurrentUser, db: DbSession) -> list[Alpha]:
    """Возвращает альфы текущего пользователя, начиная с самых новых."""
    rows = db.scalars(
        select(Alpha).where(Alpha.user_id == user.id).order_by(Alpha.created_at.desc())
    )
    return list(rows)


@router.get("/{alpha_id}", response_model=AlphaOut)
def get_alpha(alpha_id: int, user: CurrentUser, db: DbSession) -> Alpha:
    """Возвращает одну из альф текущего пользователя."""
    return _owned(db, user, alpha_id)


@router.patch("/{alpha_id}", response_model=AlphaOut)
def update_alpha(
    alpha_id: int, payload: AlphaUpdate, user: CurrentUser, db: DbSession, scope: PluginScope
) -> Alpha:
    """Обновляет поля альфы; новая формула проходит повторную проверку."""
    alpha = _owned(db, user, alpha_id)
    if payload.formula is not None and payload.formula != alpha.formula:
        compile_formula(payload.formula, scope)
        alpha.formula = payload.formula
        alpha.ai_summary = {}  # После изменения формулы старое AI-описание больше неактуально.
    if payload.name is not None:
        alpha.name = payload.name
    if payload.description is not None:
        alpha.description = payload.description
    db.commit()
    db.refresh(alpha)
    return alpha


@router.post("/{alpha_id}/summary", response_model=SummaryResult)
def generate_alpha_summary(
    alpha_id: int,
    user: CurrentUser,
    db: DbSession,
    client: LlmClientDep,
    lang: Literal["ru", "en"] = "ru",
) -> SummaryResult:
    """Создаёт или обновляет краткое описание смысла альфы для выбранного языка и сохраняет его.
    Используется явный ``POST``: обычный ``GET`` никогда не вызывает LLM.
    Если LLM не настроена или провайдер вернул ошибку, общий обработчик приложения
    возвращает соответственно ``503`` или ``502``.
    """
    alpha = _owned(db, user, alpha_id)
    text = summarize_alpha(client, alpha.formula, lang)
    alpha.ai_summary = {**alpha.ai_summary, lang: text}
    db.commit()
    return SummaryResult(lang=lang, summary=text)


@router.delete("/{alpha_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_alpha(alpha_id: int, user: CurrentUser, db: DbSession) -> Response:
    """Удаляет одну из альф текущего пользователя."""
    alpha = _owned(db, user, alpha_id)
    db.delete(alpha)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
