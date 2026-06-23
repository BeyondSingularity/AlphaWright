"""Словарь DSL — статические публичные данные для редактора формул.

Словарь доступен только для чтения и не требует аутентификации, как пресеты
инструментов. Операторы и входные данные являются справочной информацией,
которую frontend использует для подсветки синтаксиса, автодополнения и подсказок
при наведении.

Структура DSL берётся из :mod:`backend.dsl.signatures`, поэтому она синхронизирована
с проверкой типов. Описания на обычном языке и примеры берутся из
:mod:`backend.dsl.docs`, то есть из того же источника, который используется
в промптах для LLM. Благодаря этому документация и подсказки для LLM не расходятся.
"""

from __future__ import annotations

from fastapi import APIRouter

from backend.api.deps import CurrentUser, PluginScope
from backend.api.schemas.dsl import (
    InputDocOut,
    Meaning,
    OperatorDocOut,
    PreviewOut,
    PreviewRequest,
    SpecialFormOut,
    VocabularyOut,
)
from backend.api.services.preview import run_preview
from backend.dsl.docs import INPUT_DOCS, OPERATOR_DOCS, SPECIAL_FORMS, render_signature
from backend.dsl.signatures import INDCLASS_LEVELS, INPUTS, OPERATORS

router = APIRouter(prefix="/dsl", tags=["dsl"])


@router.get("/vocabulary", response_model=VocabularyOut)
def get_vocabulary() -> VocabularyOut:
    """Возвращает встроенный словарь DSL: операторы с арностью, сигнатурой, описанием и примером,
    входные данные, уровни отраслевой классификации и специальные формы на двух языках."""
    operators = [
        OperatorDocOut(
            name=name,
            arity=OPERATORS[name].arity_label(),
            signature=render_signature(name),
            meaning=Meaning(ru=doc.meaning.ru, en=doc.meaning.en),
            example=doc.example,
        )
        for name, doc in sorted(OPERATOR_DOCS.items())
    ]
    inputs = [
        InputDocOut(
            name=name,
            meaning=Meaning(ru=INPUT_DOCS[name].meaning.ru, en=INPUT_DOCS[name].meaning.en),
        )
        for name in INPUTS
    ]
    special_forms = [
        SpecialFormOut(
            form=form.form,
            meaning=Meaning(ru=form.meaning.ru, en=form.meaning.en),
            example=form.example,
        )
        for form in SPECIAL_FORMS
    ]
    return VocabularyOut(
        operators=operators,
        inputs=inputs,
        indclass_levels=list(INDCLASS_LEVELS),
        special_forms=special_forms,
    )


@router.post("/preview", response_model=PreviewOut)
def preview(req: PreviewRequest, user: CurrentUser, scope: PluginScope) -> PreviewOut:
    """Вычисляет формулу на фиксированной синтетической выборке.

    Возвращает использованные входные данные и выходной сигнал. Эндпоинт требует
    аутентификации, но не требует токен брокера, так как данные синтетические.
    Это позволяет новому пользователю проверить результат формулы до настройки
    внешних подключений. Некорректная формула возвращает обычный ``422`` с указанием
    позиции ошибки.
    """
    result = run_preview(req.formula, scope)
    return PreviewOut(
        timestamps=result.timestamps,
        tickers=result.tickers,
        inputs=result.inputs,
        signal=result.signal,
        sectors=result.sectors,
    )
