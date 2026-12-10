# Tasks

## 1. Единая точка входа

- [x] 1.1 В `app/main.py` добавить `main()`: `get_settings()` → `logging.basicConfig(...)` → `uvicorn.run(create_app(settings), host, port, log_level)`. Убрать модульный `app = create_app()`. Проверка: `uv run pytest -q` зелёный (тесты импортируют `create_app`).
- [x] 1.2 Удалить `app/__main__.py` вместе с `sys.path`-костылём. Проверка: `uv run python -c "import app.main"` без ошибок импорта.
- [x] 1.3 В `pyproject.toml` добавить `[build-system]` (hatchling), `[project.scripts] smart-doctor = "app.main:main"`, `[tool.hatch.build.targets.wheel] packages = ["app"]`. Проверка: `uv lock` и `uv sync` проходят, в `.venv` появляется скрипт `smart-doctor`.

## 2. Запуск в контейнере и документация

- [x] 2.1 `backend/Dockerfile`: `CMD ["python", "app/__main__.py"]` → `CMD ["smart-doctor"]`. Проверка: `docker compose build backend` собирается (если Docker недоступен — ревью diff).
- [x] 2.2 Заменить `python app/__main__.py` на `uv run smart-doctor` в `backend/README.md`, `backend/AGENTS.md`, `.env.example`. Проверка: grep по репозиторию не находит `app/__main__.py` / `python app/__main__.py`.

## 3. Чистка docstring'ов и комментариев

- [x] 3.1 Свести все module-level docstring'и к одной строке в `backend/app/**`. Проверка: `uv run pytest -q` зелёный.
- [x] 3.2 Свести docstring'и классов/функций/методов к одной строке; строки-описания после констант удалить. Проверка: `uv run ruff check .` и `uv run pytest -q` зелёные.

## 4. Интеграционная проверка

- [x] 4.1 `uv run smart-doctor` стартует, `curl http://127.0.0.1:8000/health` → 200, Swagger `/docs` открывается. Проверка: команды выполняются и возвращают ожидаемый результат.
