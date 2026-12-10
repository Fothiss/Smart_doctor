# Tasks

## 1. Домен

- [x] 1.1 Создать `app/domain/` и перенести туда модели: `Guideline`, `GuidelineStatus` (из `schemas/guideline.py`), `Chunk`, `ChunkRect`, `BBox` (из `schemas/chunk.py`), `Citation` (из `schemas/chat.py`); `Line`, `PageText` — в `domain/pdf.py`. Проверка: `uv run pytest -q` зелёный.
- [x] 1.2 Перенести чистые правила `icd`, `citations`, `chunking` в `domain/`. Проверка: `uv run pytest tests/test_icd.py tests/test_citations.py tests/test_chunking.py -q` зелёные.
- [x] 1.3 Свести доменные ошибки в `domain/errors.py` (`AppError`, `DomainError`, `Guideline*`, `Chat*`, `Protocol*`, `Indexing*`, `InvalidIcdCode`). Проверка: `uv run pytest -q` зелёный.

## 2. Инфраструктура и порты

- [x] 2.1 Перенести `clients/embeddings.py`, `clients/llm.py`, `clients/vector_store.py` в `infrastructure/`; порты `Embedder`/`LLMClient` — в `domain/ports.py`. Проверка: `uv run pytest tests/test_embeddings.py tests/test_llm_client.py tests/test_vector_store.py -q` зелёные.
- [x] 2.2 Перенести `pdf_text.py` в `infrastructure/`, возвращая `domain.pdf`-типы; ошибки PDF — в `infrastructure/errors.py`. Проверка: `uv run pytest tests/test_pdf_text.py -q` зелёный.

## 3. Application

- [x] 3.1 Перенести use-case сервисы (`guidelines`, `indexing`, `chat`, `retrieval`, `query_rewrite`, `protocols`, `prompts/`) в `application/`. Проверка: `uv run pytest -q` зелёный.
- [x] 3.2 Проверить, что `application/` импортирует только `domain` и порты (нет импортов из `infrastructure`/`api`). Проверка: ревью импортов.

## 4. API и ошибки

- [x] 4.1 Перенести роутеры в `api/routers/`, DTO — в `api/schemas/`, `dependencies.py` — в `api/`. Проверка: `uv run pytest tests/test_*_api.py -q` зелёные.
- [x] 4.2 Ввести `api/errors.py` (exception handlers `AppError` → HTTP) и убрать ручные `except` из роутеров. Проверка: `uv run pytest -q` зелёный, статусы совпадают.

## 5. Сборка и документация

- [x] 5.1 Обновить `runtime.py`, `main.py`, `api/dependencies.py` под новые пути. Проверка: `uv run smart-doctor` + `/health` → 200.
- [x] 5.2 Обновить `backend/AGENTS.md` (структура слоёв) и `backend/README.md`. Проверка: ревью.
- [x] 5.3 Полный прогон: `uv run ruff check .`, `uv run ruff format --check`, `uv run pytest -q`.

## Workflow follow-up

- Если clean-arch применяется первым — обновить пути в `tasks.md` change `backend-async-clients`.
- Заархивировать change после ревью.
