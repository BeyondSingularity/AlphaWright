"""Каталог шаблонных альф — стартовая точка для начинающих пользователей.

Каталог доступен только для чтения и не требует аутентификации, как пресеты
инструментов и словарь DSL. Пользователь может просмотреть шаблоны, понять идею
по описанию и загрузить готовую формулу в редактор.

Содержимое каталога статично и находится в модуле :mod:`backend.catalog`.
Отдельный тест компилирует каждую формулу, поэтому шаблон с ошибкой не попадёт
в поставку.
"""

from __future__ import annotations

from fastapi import APIRouter

from backend.api.schemas.catalog import LocalizedText, TemplateOut
from backend.catalog import get_catalog

router = APIRouter(prefix="/catalog", tags=["catalog"])


@router.get("", response_model=list[TemplateOut])
def list_templates() -> list[TemplateOut]:
    """Возвращает все стартовые шаблоны: формулу, категорию, название и описание на двух языках."""
    return [
        TemplateOut(
            slug=t.slug,
            category=t.category,
            formula=t.formula,
            name=LocalizedText(ru=t.name_ru, en=t.name_en),
            description=LocalizedText(ru=t.description_ru, en=t.description_en),
        )
        for t in get_catalog()
    ]
