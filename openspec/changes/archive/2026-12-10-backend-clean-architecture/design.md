# Design

## Context

Сейчас `app/` делится на `routers/`, `services/`, `clients/`, `schemas/`, `config/`. `services/` смешивает use-case классы, доменные правила (`icd`, `citations`, `chunking`) и инфраструктуру (`pdf_text`). Ошибки определены в 9 модулях, роутеры ловят их вручную (47 `except`). Домен и API используют одни и те же Pydantic-модели (`Guideline`, `Chunk`). См. proposal.md — Why.

## Goals / Non-Goals

**Goals:**

- Явные слои `domain` / `application` / `infrastructure` / `api` с зависимостями строго внутрь.
- Домен и его правила не зависят от FastAPI, БД, LLM и pdfplumber.
- Единый `AppError` + централизованный HTTP-маппинг.
- HTTP-контракт, статусы и формат ответов не меняются.

**Non-Goals:**

- Не менять API, статусы, формат ошибок.
- Не вводить Repository Pattern / Unit of Work поверх простой файловой ФС.
- Не переводить клиентов на async (это `backend-async-clients`).
- Не добавлять зависимости.

## Decisions

### 1. Целевая структура

```text
backend/app/
├── domain/
│   ├── models.py       Guideline, GuidelineStatus, Chunk, ChunkRect, BBox, Citation
│   ├── pdf.py          Line, PageText (чистые value objects)
│   ├── errors.py       AppError, DomainError + доменные ошибки
│   ├── ports.py        Embedder, LLMClient (+ VectorStore/PdfReader при необходимости)
│   ├── icd.py
│   ├── citations.py
│   └── chunking.py
├── application/
│   ├── guidelines.py   GuidelineService (файловое хранилище)
│   ├── indexing.py     GuidelineIndexer
│   ├── chat.py         ChatService
│   ├── retrieval.py    RetrievalService
│   ├── query_rewrite.py
│   ├── protocols.py    ProtocolService
│   └── prompts/
├── infrastructure/
│   ├── embeddings.py   CloudRuEmbedder
│   ├── llm.py          GigaChatClient
│   ├── vector_store.py ChunkVectorStore
│   ├── pdf_text.py     pdfplumber-адаптер (возвращает domain.pdf)
│   └── errors.py       ошибки внешних систем
├── api/
│   ├── routers/
│   ├── schemas/        только DTO
│   ├── dependencies.py
│   └── errors.py       exception handlers
├── config/
├── runtime.py
└── main.py
```

### 2. Направление зависимостей

- `domain` не импортирует ничего из `application`/`infrastructure`/`api`.
- `application` зависит только от `domain` (модели, порты, ошибки).
- `infrastructure` реализует порты `domain` и зависит от `domain`.
- `api` зависит от `application` и `domain`, мапит ошибки в HTTP.
- `config` — общий для всех, но без импортов из слоёв.

### 3. Ошибки и HTTP-маппинг

- `domain/errors.py`: `AppError`, `DomainError` + доменные ошибки (`Guideline*`, `Chat*`, `Protocol*`, `Indexing*`, `InvalidIcdCode`).
- `infrastructure/errors.py`: `AppError`-подклассы внешних систем (`Embedding*`, `LLM*`, `VectorStore*`, `PdfText*`).
- `api/errors.py`: один `exception_handler` для `AppError` → HTTP-статус по типу (400/404/409/502/503). Роутеры больше не ловят ошибки вручную.

### 4. Доменные модели vs DTO

- `domain/models.py`: `Guideline`, `GuidelineStatus`, `Chunk`, `ChunkRect`, `BBox`, `Citation` — Pydantic допустим как value objects, без импортов из `api`/`infrastructure`.
- `api/schemas/`: request/response DTO (`ChatAskRequest`, `ChatAnswer`, `ProtocolDraftRequest`, …). Где форма 1:1 — тонкий алиас или прямая ссылка на доменную модель, но без бизнес-логики.
- `pdf_text.py` (infra) возвращает `domain.pdf.Line/PageText`, чтобы `chunking` (domain) не зависел от инфраструктуры.

### 5. `GuidelineService` остаётся application-сервисом с файловым I/O

Порт/репозиторий не вводим: один потребитель, простая ФС. Осознанное упрощение против «идеального» clean architecture.

### 6. Порты вводятся только для реальных адаптеров

`Embedder`, `LLMClient` уже Protocols — переносятся в `domain/ports.py`. Для `ChunkVectorStore`/`pdf_text` при необходимости вводится минимальный `Protocol`; новых «на будущее» абстракций не создаём.

## Risks / Trade-offs

- [Большой diff и churn импортов] → по слоям снизу вверх (domain → infrastructure → application → api), после каждого шага `ruff` + `pytest`.
- [Порты «на будущее»] → только для реального адаптера; `GuidelineService` в репозиторий не разворачиваем.
- [Пересечение с `backend-async-clients`] → см. Open Questions.
- [Доменные модели на Pydantic] → допустимо (value objects), но без HTTP/БД-деталей.

## Open Questions

- **Порядок с `backend-async-clients`.** Оба change меняют одни и те же файлы. Варианты: (a) сначала async (12 задач уже есть), потом clean-arch; (b) сначала clean-arch, потом обновить пути в задачах async; (c) объединить. Решить до apply.
