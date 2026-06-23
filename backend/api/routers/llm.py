"""Вспомогательные LLM-эндпоинты: перевод обычного описания в DSL-формулу.

Функция является необязательной. Эндпоинт ``/translate`` преобразует текстовое
описание в проверенную DSL-формулу: некорректная формула не возвращается наружу,
подробнее см. :mod:`backend.llm.translator`.

Если ключ LLM-провайдера не настроен, клиент считается ненастроенным, а общий
обработчик приложения возвращает корректный ``503`` вместо ошибки выполнения.
Наличие настройки этой функции публикуется через ``GET /api/meta`` в поле
``llm_enabled``, чтобы frontend мог скрыть соответствующий интерфейс ещё до входа
пользователя.

"""

from __future__ import annotations

from fastapi import APIRouter

from backend.api.config import get_settings
from backend.api.deps import CurrentUser, LlmClientDep
from backend.api.schemas.llm import TranslateRequest, TranslateResult
from backend.llm.translator import translate

router = APIRouter(prefix="/llm", tags=["llm"])


@router.post("/translate", response_model=TranslateResult)
def translate_formula(
    payload: TranslateRequest, user: CurrentUser, client: LlmClientDep
) -> TranslateResult:
    """Преобразует обычное текстовое описание в проверенную DSL-формулу."""
    result = translate(client, payload.prompt, max_repairs=get_settings().llm_translate_max_repairs)
    return TranslateResult(dsl=result.formula, type=result.dsl_type)
