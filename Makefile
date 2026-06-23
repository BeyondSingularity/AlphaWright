.PHONY: install test lint format typecheck check up down migrate warm-cache warm-replay-cache user seed-demos

# Если рядом есть .env, передаем его в тестовые команды, чтобы локально могли
# запускаться live-интеграционные тесты, например с TINVEST_TOKEN. В CI .env нет,
# поэтому аргумент остается пустым, а такие тесты штатно пропускаются.
ENV_FILE_ARG := $(if $(wildcard .env),--env-file .env,)

install:
	uv sync

test:
	uv run $(ENV_FILE_ARG) pytest

lint:
	uv run ruff check .

format:
	uv run ruff format .

typecheck:
	uv run mypy

# Локальный аналог CI-проверок.
check: lint typecheck test
	uv run ruff format --check .

# --- Runtime-стек приложения ---

# Поднимает полный стек: Postgres, backend и nginx. Backend применяет миграции
# при запуске. Dev-база Postgres доступна на хосте через порт 5432.
up:
	docker compose up -d --build

down:
	docker compose down

# Применяет миграции к dev-базе Postgres с хоста. При `make up` backend выполняет
# то же действие самостоятельно.
migrate:
	uv run $(ENV_FILE_ARG) alembic upgrade head

# Заранее загружает данные для пресетов вселенной инструментов, чтобы типовой
# бэктест для непрофильного пользователя выполнялся на прогретом кэше.
# Первый запуск на пользовательской вселенной по-прежнему обращается к сети.
warm-cache:
	uv run $(ENV_FILE_ARG) python -m scripts.warm_cache

# Заранее загружает минутный архив цен исполнения 10:05 для replay:
# бумаги с доступным short и пресет top-50. Команда медленная, обычно запускается
# один раз; получившийся parquet фиксируется в проекте. См. docs/FORWARD.md.
warm-replay-cache:
	uv run $(ENV_FILE_ARG) python -m backend.cli warm-replay-cache

# --- Расширения ---

# Управление учетными записями оператора. Нужно для закрытого экземпляра системы,
# где регистрация отключена из-за уровней расширений с выполнением кода.
# Пример: make user ARGS="create-user alice alice@example.com"
user:
	uv run $(ENV_FILE_ARG) python -m backend.cli $(ARGS)

# Устанавливает общий каталог демонстрационных расширений
# (stats / indicators / altdata) от имени USER.
# Пример: make seed-demos USER=alice
seed-demos:
	uv run $(ENV_FILE_ARG) python -m scripts.seed_demo_plugins $(USER)