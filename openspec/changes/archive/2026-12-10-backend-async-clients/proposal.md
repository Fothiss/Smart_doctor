# Proposal

## Why

Клиентский слой бэкенда наполовину синхронный: LLM уже async (`await chain.ainvoke`), но embeddings (`OpenAI`) и Qdrant (`QdrantClient`) — синхронные, и их блокирующие вызовы оборачиваются в `asyncio.to_thread`. Плюс часть роутеров объявлена `async def` при синхронном теле, из-за чего они блокируют event loop. Модель параллелизма непоследовательна: async «где-то», а не по единому правилу.

## What Changes

- Порты `Embedder` и `VectorStore` в `domain/ports.py` → async; адаптеры `CloudRuEmbedder` (`infrastructure/embeddings.py`) и `ChunkVectorStore` (`infrastructure/vector_store.py`) → async (`AsyncOpenAI`, `AsyncQdrantClient`).
- `LLMClient` уже async — без изменений; `PdfReader` остаётся синхронным (CPU-bound, вызывается через `to_thread`).
- `Runtime.close()` и `Runtime.delete_guideline()` становятся async; `main.py` lifespan делает `await resolved.close()`.
- Фоновый воркер индексации (`application/indexing.py`) переводится с потока на asyncio-задачу; PDF-парсинг внутри остаётся в `to_thread`.
- `RetrievalService.search` (`application/retrieval.py`) — прямые `await` к эмбеддеру/хранилищу вместо `to_thread`.
- Роутеры (`api/routers/`) переходят на `await` async-сервисов; обработчики чисто файловых операций остаются синхронными (`def`).
- `tests/*` и `tests/fakes.py` переписываются на async; `eval/run.py` и `eval/dump_chunks.py` — прямые `await`.

Граница: async — для сетевых клиентов; threadpool — для CPU-bound (PDF-парсинг) и мелкой файловой I/O (манифесты). HTTP-контракт, статусы, форматы ответов и бизнес-логика не меняются.

## Capabilities

### New Capabilities

Нет: изменения не вводят новое поведение системы.

### Modified Capabilities

Нет: требования существующих спецификаций не меняются — это чистый рефакторинг модели параллелизма (в change задан `skip_specs: true`).

## Impact

- `backend/app/domain/ports.py`, `backend/app/infrastructure/{embeddings,vector_store,llm}.py` (llm уже async — без изменений).
- `backend/app/application/{retrieval,indexing,chat,query_rewrite}.py`, `backend/app/runtime.py`.
- `backend/app/api/routers/*.py`, `backend/app/main.py` (lifespan).
- `backend/tests/**` (≈10 файлов) и `backend/tests/fakes.py`; `backend/eval/{run,dump_chunks}.py`.
- Новая зависимость не добавляется: `AsyncQdrantClient` и `AsyncOpenAI` уже есть в установленных пакетах.
