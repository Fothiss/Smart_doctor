# Design

## Context

Сборка приложения и запуск процесса разнесены по двум файлам: `app/main.py` содержит `create_app()` и модульный `app = create_app()`, а `app/__main__.py` — `main()`, который поднимает uvicorn и ради запуска файлом делает `sys.path.insert(...)`. Проект объявлен как virtual-пакет (`uv.lock: source = { virtual = "." }`, в `pyproject.toml` нет `[build-system]`), поэтому пакет не устанавливается, а `import app` работает только из `backend/`.

## Goals / Non-Goals

**Goals:**
- Один файл — одна точка входа; запуск `uv run smart-doctor`.
- Убрать `sys.path`-костыль.
- Точечно почистить docstring'и/комментарии, не затронув ценное.

**Non-Goals:**
- Не менять HTTP-контракт, статусы, форматы ответов, бизнес-логику.
- Не переводить клиенты на async (это отдельный change).
- Не трогать полезные комментарии (бизнес-правила, контракты, особенности внешних систем).

## Decisions

### 1. Единый `app/main.py`: `create_app()` + `main()`, без модульного `app`

`main()` собирает приложение сам — `app = create_app(settings)` — и передаёт его в `uvicorn.run(...)`. Модульный `app = create_app()` удаляется: его использует только удаляемый `__main__.py`, а строка `uvicorn app.main:app` нигде в репозитории не встречается (проверено grep).

Альтернатива — оставить модульный `app` ради `uvicorn app.main:app` — отклонена: потребителей нет, а сборка приложения при импорте — лишний побочный эффект.

### 2. Запуск через console script: hatchling + `[project.scripts]`

В `pyproject.toml` добавляется:

```toml
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project.scripts]
smart-doctor = "app.main:main"

[tool.hatch.build.targets.wheel]
packages = ["app"]
```

Проект становится устанавливаемым, `uv run smart-doctor` запускает `main()`, пакет ставится в `.venv`.

Альтернатива — `uv run python -m app.main` без build-backend — отклонена: команда громоздкая, а пакет остаётся неустановленным (сохраняется зависимость от CWD). hatchling — build-зависимость (не рантайм), стандартная и минимальная.

### 3. Dockerfile и документация

`backend/Dockerfile`: `CMD ["python", "app/__main__.py"]` → `CMD ["smart-doctor"]` (в runtime-образе `PATH` уже включает `/app/.venv/bin`). В `backend/README.md`, `backend/AGENTS.md`, `.env.example`: `uv run smart-doctor`.

### 4. Чистка docstring'ов/комментариев

Docstring'и сохранены, но сведены к **одной строке**: у каждой функции/метода/класса/модуля остаётся краткое описание (первая строка исходного docstring), многострочные «портянки» удалены. Строки-описания после констант удалены — они избыточны. Не тронуты: строки-промпты (`CHAT_SYSTEM`, `REWRITE_SYSTEM`), `description=` у Pydantic-полей и обычные `#`-комментарии внутри кода. Сделано AST-скриптом.

## Risks / Trade-offs

- [Пакет становится устанавливаемым] → `uv.lock` пересоберётся (`uv lock`), появится build-зависимость hatchling; проверить `uv run smart-doctor` локально и сборку Docker.
- [Удаление модульного `app`] → если вне репозитория используется `uvicorn app.main:app`, он сломается; в самом репозитории потребителей нет.
- [Чистка docstring'ов] → риск задеть ценный комментарий; критерии в Decisions 4, ревью diff по каждому файлу.
