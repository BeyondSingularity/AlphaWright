# syntax=docker/dockerfile:1
# Backend-образ: Python 3.13 под управлением uv, зависимости берутся из lockfile.
# Сначала устанавливаются зависимости по pyproject.toml и uv.lock, а исходный код
# копируется позже. Поэтому изменения кода не заставляют заново собирать слой
# с зависимостями.
FROM ghcr.io/astral-sh/uv:python3.13-bookworm-slim

WORKDIR /app
# Индекс пакетов T-Bank для SDK иногда отвечает медленно, поэтому увеличиваем
# тайм-аут uv относительно значения по умолчанию.
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_HTTP_TIMEOUT=180

# supercronic используется сервисом cron из docker-compose.yml для запуска
# forward-тестов по расписанию. Он работает на переднем плане, наследует окружение
# контейнера и пишет логи в stdout. Бинарный файл закреплен версией и checksum.
# Слой расположен до копирования исходного кода, чтобы изменения кода не вызывали
# повторную загрузку supercronic.
ADD --checksum=sha256:5adff01c5a797663948e656d2b61d10932369ee437eb5cb54fa872b2960f222b \
    https://github.com/aptible/supercronic/releases/download/v0.2.46/supercronic-linux-amd64 \
    /usr/local/bin/supercronic
RUN chmod +x /usr/local/bin/supercronic

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project --no-dev

COPY . .
RUN uv sync --frozen --no-dev

EXPOSE 8000
CMD ["uv", "run", "uvicorn", "backend.api.main:app", "--host", "0.0.0.0", "--port", "8000"]