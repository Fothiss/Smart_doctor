# Proposal

## Why

В бэкенде две точки входа — `app/main.py` (сборка приложения) и `app/__main__.py` (запуск uvicorn) — которые выглядят как дубль и вводят в заблуждение. Запуск идёт через костыль `sys.path.insert(...)`, который нужен только из-за запуска файлом, а не пакетом. Параллельно код перегружен docstring'ами и комментариями, пересказывающими имена и очевидный код, из-за чего ценные пояснения тонут в шуме.

## What Changes

- Свести `app/main.py` и `app/__main__.py` в один файл: в `app/main.py` остаются `create_app()` и новый `main()` (запуск uvicorn); `app/__main__.py` удаляется.
- Запуск через uv-консольный скрипт: добавить `[build-system]` (hatchling) и `[project.scripts] smart-doctor = "app.main:main"` в `pyproject.toml`. Команда запуска — `uv run smart-doctor`.
- Убрать `sys.path.insert(...)`-костыль: пакет ставится в `.venv`, `import app` работает из любого каталога.
- Обновить места, где упомянут `python app/__main__.py`: `backend/Dockerfile` (`CMD ["smart-doctor"]`), `backend/README.md`, `backend/AGENTS.md`, `.env.example`.
- Точечно вычистить избыточные docstring'и/комментарии в `backend/app/**`: однострочные module-level заголовки и пересказы имён/кода. Ценные пояснения (бизнес-правила, контракты, особенности внешних систем, Windows-специфика) сохраняются.

## Capabilities

### New Capabilities

Нет: изменения не вводят новое поведение системы.

### Modified Capabilities

Нет: требования существующих спецификаций не меняются — это чистый рефакторинг, тулинг и документация (в change задан `skip_specs: true`).

## Impact

- `backend/app/main.py`, удаление `backend/app/__main__.py`.
- `backend/pyproject.toml` (build-system + console script), `backend/uv.lock` (регенерация после `uv lock`).
- `backend/Dockerfile`, `backend/README.md`, `backend/AGENTS.md`, `.env.example`.
- Точечные правки docstring'ов/комментариев в `backend/app/**`.
- HTTP-контракт и поведение не меняются; `from app.main import create_app` в тестах продолжает работать.
