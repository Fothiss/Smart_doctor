# Proposal

## Why

Каталог `services/` стал свалкой из трёх ответственностей: use-case классы (`GuidelineService`, `ChatService`, …), чистые доменные правила (`icd`, `citations`, `chunking`) и инфраструктура (`pdf_text` через `pdfplumber`), плюс `prompts/`. Ошибки размазаны по сервисам и клиентам, а роутеры ловят их вручную: в `routers/` 47 `except`, `chat.py` — 6 типов подряд. `schemas/` смешивает API-контракт и доменные сущности (`Guideline`, `Chunk` хранятся в `meta.json` и Qdrant). Границы слоёв неявные, поэтому «сервисный слой» не читается как слой бизнес-логики.

## What Changes

- Реструктурировать `backend/app/` по слоям Clean Architecture:
  - `domain/` — сущности, value objects, доменные правила и ошибки;
  - `application/` — сценарии (use cases) поверх портов и домена;
  - `infrastructure/` — адаптеры внешних систем (Qdrant, LLM, embeddings, PDF, файлы);
  - `api/` — HTTP-маршруты, DTO и маппинг ошибок;
  - `config/` — настройки; `runtime.py` / `main.py` — composition root.
- Ввести порты (`Protocol`) для внешних зависимостей; адаптеры реализуют их в `infrastructure/`.
- Свести ошибки к общей базе `AppError` и централизованному HTTP-маппингу (exception handlers в `api/`); роутеры перестают ловить по 5–6 типов вручную.
- Разделить `schemas/`: доменные модели — в `domain/`, API-DTO — в `api/schemas/`.
- Обновить `backend/AGENTS.md` (структура слоёв) и `backend/README.md`.

## Capabilities

### New Capabilities

Нет: изменения не вводят новое поведение системы.

### Modified Capabilities

Нет: HTTP-контракт, статусы, формат ответов и бизнес-логика не меняются — это чистый рефакторинг структуры (в change задан `skip_specs: true`).

## Impact

- Весь `backend/app/**` — перенос файлов и правка импортов.
- `backend/tests/**` — обновить импорты на новые пути; поведение тестов не меняется.
- `backend/AGENTS.md`, `backend/README.md`.
- Пересекается с незакрытым `backend-async-clients` (те же файлы): порядок применения нужно определить до старта.
