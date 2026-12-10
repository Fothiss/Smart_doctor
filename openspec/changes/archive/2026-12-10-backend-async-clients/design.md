# Design

## Context

Текущий расклад async/sync: `GigaChatClient.structured()` (`infrastructure/llm.py`) уже async (`await chain.ainvoke`); `CloudRuEmbedder.encode_*` (`infrastructure/embeddings.py`) синхронны (`OpenAI`), `ChunkVectorStore` (`infrastructure/vector_store.py`) синхронен (`QdrantClient`). Порт `Embedder`/`VectorStore` объявлены в `domain/ports.py` и синхронны. Блокирующие вызовы оборачиваются в `asyncio.to_thread` в `application/retrieval.py` и `application/indexing.py`. Ряд роутеров (`api/routers/`) объявлен `async def` при синхронном теле — блокируют event loop. `pytest-asyncio` уже настроен (`asyncio_mode = "auto"`).

## Goals / Non-Goals

**Goals:**

- Единое правило: async для сетевых клиентов (Qdrant, embeddings, LLM), threadpool для CPU-bound и файловой I/O.
- Убрать `asyncio.to_thread` там, где I/O становится по-настоящему async.
- Сохранить HTTP-контракт, статусы, форматы ответов и бизнес-логику.

**Non-Goals:**

- Не переводить на `aiofiles` манифесты и PDF (мелкие файлы; pdfplumber — CPU-bound, остаётся в `to_thread`).
- Не менять публичный API, имена сущностей, формат ошибок.
- Не трогать `LLMClient` (уже async) и `PdfReader` (остаётся синхронным).

## Decisions

### 1. Async-порты и адаптеры вместо sync + `to_thread`

`AsyncQdrantClient` (поддерживает `path=` и `:memory:`) и `AsyncOpenAI` уже есть в установленных версиях — новых зависимостей не требуется. `Embedder`/`VectorStore` в `domain/ports.py` становятся async-интерфейсами; `CloudRuEmbedder` (`infrastructure/embeddings.py`) хранит `AsyncOpenAI` и закрывается через `aclose()` в `Runtime.close()`; `ChunkVectorStore` (`infrastructure/vector_store.py`) — на `AsyncQdrantClient`.

Альтернатива — оставить sync-клиенты и только исправить mislabeled-роутеры (`def`): отклонена решением пользователя — берём полный async клиентов.

### 2. Воркер индексации: поток → asyncio-задача

Текущий «один слот» (`_running` + `mark_queued`) в `application/indexing.py` сохраняется, но фоновая работа становится `asyncio.create_task`. PDF-парсинг (`PdfReader`) остаётся синхронным (CPU-bound) и вызывается через `await asyncio.to_thread(self._pdf_reader.read_pages, ...)`. Обязательные моменты: исключение в задаче не должно молча теряться (обёртка с `try/except` + `_fail`, либо `add_done_callback`), `is_running()` проверяет состояние задачи, при остановке приложения задача отменяется до закрытия клиентов.

### 3. Порядок закрытия и жизненный цикл

`Runtime.close()` становится async: `await store.close()` → `await embedder.aclose()` (клиенты закрываются, соединения освобождаются). `lifespan` в `main.py` делает `await resolved.close()` в `finally`.

`Runtime.store` тоже становится async-методом: ленивая сборка хранилища вызывает `await ChunkVectorStore.build(...)` (а он — `ensure_collection`), поэтому `Runtime.store` больше не может быть sync-свойством. Вызовы обновлены (`await runtime.store()`), API-тесты переведены на async.

### 4. Файловые обработчики остаются `def`

Обработчики `api/routers/`, которые делают только синхронную файловую I/O (`list/get/get_file` — чтение манифестов, отдача PDF), остаются `def`: FastAPI сам уводит их в threadpool. `async def` остаётся только там, где есть реальный `await` (загрузка multipart, чат, удаление через Qdrant, индексация).

### 5. Тесты и eval

`pytest-asyncio` в режиме `auto` уже обрабатывает async-тесты. `tests/fakes.py` (`FakeEmbedder`) и фикстуры (`memory_store` на `AsyncQdrantClient(":memory:")`) становятся async. В `eval/run.py`/`eval/dump_chunks.py` вызовы `asyncio.to_thread(embedder.encode_query, ...)` заменяются прямыми `await`.

## Risks / Trade-offs

- [AsyncQdrantClient local-режим] → локальный сервер всё равно крутится в фоне; прогон `test_vector_store` подтверждает эквивалентность поведения.
- [Жизненный цикл asyncio-задачи] → asyncio молча глотает исключения задачи; обязательна явная обработка отказа и отмена при shutdown.
- [Объём тестов ≈10 файлов] → самая крупная часть работы; конвертировать снизу вверх (порты/адаптеры → application → api), тесты на каждом слое.
- [Смена модели потоков] → HTTP-контракт неизменен, но поведение под нагрузкой меняется; интеграционный прогон (`/health`, чат, индексация) обязателен.
