"""FastAPI-приложение: подключение роутеров и преобразование доменных ошибок в 4xx.

Обработчики исключений уровня приложения переводят ошибки нижних слоев в корректные
ошибки клиента вместо внутренних ошибок ``500``:

- :class:`DslError` — ошибка разбора или проверки типов — преобразуется в ``422``
  с позицией в исходной формуле. Так гарантия DSL-формализации — "ошибки
  обнаруживаются до запуска и указывают позицию" — сохраняется на границе API
  во всех местах, где компилируется формула: создание alpha, валидация alpha,
  запуск backtest.
- :class:`UnknownUniverseError` преобразуется в ``422``, поскольку неизвестное
  имя preset-набора является ошибкой клиентского запроса.
"""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from t_tech.invest import RequestError

from backend.api.routers import (
    alphas,
    auth,
    backtests,
    catalog,
    dsl,
    forward,
    health,
    instruments,
    libraries,
    llm,
    meta,
    replays,
)
from backend.data.universe import UnknownUniverseError
from backend.dsl import DslError
from backend.llm.errors import LlmNotConfiguredError, LlmRequestError
from backend.llm.translator import TranslationError
from backend.plugins import PluginExecutionError, PluginManifestError

#: Названия gRPC-статусов, которые означают некорректный токен, а не недоступность брокера.
_TOKEN_REJECTED = {"UNAUTHENTICATED", "PERMISSION_DENIED"}

app = FastAPI(
    title="AlphaWright API",
    description="Build, validate, and backtest trading alphas on MOEX.",
    version="0.1.0",
)


@app.exception_handler(DslError)
async def _dsl_error_handler(request: Request, exc: DslError) -> JSONResponse:
    body: dict[str, object] = {"detail": exc.message}
    if exc.pos is not None:
        body["line"] = exc.pos.line
        body["column"] = exc.pos.column
    return JSONResponse(status_code=422, content=body)


@app.exception_handler(UnknownUniverseError)
async def _unknown_universe_handler(request: Request, exc: UnknownUniverseError) -> JSONResponse:
    return JSONResponse(status_code=422, content={"detail": str(exc)})


@app.exception_handler(PluginManifestError)
async def _plugin_manifest_handler(request: Request, exc: PluginManifestError) -> JSONResponse:
    """Некорректная plugin-библиотека является ошибкой клиента.

    Сюда относятся ошибки manifest, тела alias или payload. Как и ошибка DSL,
    такая ошибка возвращается как ``422``, а не как ``500``.
    """
    return JSONResponse(status_code=422, content={"detail": str(exc)})


@app.exception_handler(PluginExecutionError)
async def _plugin_execution_handler(request: Request, exc: PluginExecutionError) -> JSONResponse:
    """Ошибка выполнения пользовательского плагина во время backtest.

    Если плагин завершился с исключением, превысил лимит времени или вернул данные
    неправильной формы, клиент получает корректный ``400``, а не внутреннюю ошибку
    сервера ``500``.
    """
    return JSONResponse(status_code=400, content={"detail": str(exc)})


@app.exception_handler(LlmNotConfiguredError)
async def _llm_not_configured_handler(request: Request, exc: LlmNotConfiguredError) -> JSONResponse:
    """LLM-функции не настроены: ключ или модель отсутствуют.
    Возможность считается неактивной для этого сервера, поэтому возвращается ``503``,
    а не внутренняя ошибка приложения.
    """
    return JSONResponse(
        status_code=503,
        content={"detail": "LLM features are not configured on this server."},
    )


@app.exception_handler(LlmRequestError)
async def _llm_request_handler(request: Request, exc: LlmRequestError) -> JSONResponse:
    """Запрос к LLM-провайдеру завершился ошибкой.
    Ошибки транспорта, авторизации или лимитов провайдера возвращаются как ``502``,
    а не как внутренняя ошибка приложения ``500``.
    """
    return JSONResponse(
        status_code=502,
        content={"detail": "The LLM provider request failed. Please try again later."},
    )


@app.exception_handler(TranslationError)
async def _translation_handler(request: Request, exc: TranslationError) -> JSONResponse:
    """Модель не смогла получить корректную формулу за отведенное число исправлений.
    Возвращается ``422`` с последней ошибкой DSL. Некорректная формула не попадает
    пользователю как успешный результат перевода.
    """
    return JSONResponse(
        status_code=422,
        content={
            "detail": "Could not translate that into a valid formula. Try rephrasing.",
            "last_error": exc.last_error,
            "attempts": exc.attempts,
        },
    )


@app.exception_handler(RequestError)
async def _broker_error_handler(request: Request, exc: RequestError) -> JSONResponse:
    """Ошибка обращения к T-Invest во время обработки запроса.
    Например, токен мог быть отозван после сохранения или брокерский сервис мог
    быть временно недоступен. В таких случаях возвращается корректный ``4xx`` или
    ``502``, а не внутренняя ошибка ``500``.
    """
    if exc.code.name in _TOKEN_REJECTED:
        return JSONResponse(
            status_code=400,
            content={"detail": "T-Invest rejected your token. Set a valid token and retry."},
        )
    return JSONResponse(
        status_code=502,
        content={"detail": "T-Invest request failed. Please try again later."},
    )


for _router in (
    health.router,
    meta.router,
    auth.router,
    alphas.router,
    backtests.router,
    instruments.router,
    dsl.router,
    catalog.router,
    libraries.router,
    llm.router,
    replays.router,
    forward.router,
):
    app.include_router(_router, prefix="/api")


@app.get("/", tags=["health"])
def root() -> dict[str, str]:
    """Служебный ответ сервиса; интерактивная документация API доступна по ``/docs``."""
    return {"service": "alphawright", "docs": "/"}
