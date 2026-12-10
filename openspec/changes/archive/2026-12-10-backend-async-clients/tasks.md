# Tasks

## 1. Async-порты и адаптеры

- [x] 1.1 `app/domain/ports.py`: `Embedder.encode_documents`/`encode_query` → `async def`. `app/infrastructure/embeddings.py`: методы `CloudRuEmbedder` → `async def`, клиент `OpenAI` → `AsyncOpenAI`, добавить `aclose()`. Проверка: `uv run pytest tests/test_embeddings.py -q` зелёный (тест переведён на async).
- [x] 1.2 `app/domain/ports.py`: `VectorStore` (`search`, `get`, `upsert`, `delete_guideline`, `close`) → `async def`. `app/infrastructure/vector_store.py`: `QdrantClient` → `AsyncQdrantClient`, методы → async. Проверка: `uv run pytest tests/test_vector_store.py -q` зелёный.
- [x] 1.3 `app/infrastructure/llm.py` — без изменений (`LLMClient` уже async). Проверка: `uv run pytest tests/test_llm_client.py -q` зелёный (регрессия).

## 2. Application и runtime

- [x] 2.1 `app/application/retrieval.py`: убрать `asyncio.to_thread`, прямой `await embedder.encode_query` и `await store.search`. Проверка: `uv run pytest tests/test_retrieval.py -q` зелёный.
- [x] 2.2 `app/application/indexing.py`: фоновый поток → asyncio-задача (сохранить «один слот»); PDF-парсинг — `await asyncio.to_thread(self._pdf_reader.read_pages, ...)`; исключения задачи обрабатываются, задача отменяется при остановке. Проверка: `uv run pytest tests/test_indexing.py -q` зелёный.
- [x] 2.3 `app/runtime.py`: `close()` и `delete_guideline()` → async (`await store.close()` / `await store.delete_guideline()`); жизненный цикл задачи индексации. Проверка: `uv run pytest tests/test_runtime.py -q` зелёный.
- [x] 2.4 `app/application/chat.py`, `app/application/query_rewrite.py`: сверить совместимость с async-клиентами (сами уже async). Проверка: `uv run pytest tests/test_chat_service.py tests/test_query_rewrite.py -q` зелёные.

## 3. Роутеры и lifespan

- [x] 3.1 `app/main.py`: lifespan делает `await resolved.close()` в `finally`. Проверка: приложение корректно завершается (тесты lifespan зелёные).
- [x] 3.2 Роутеры `app/api/routers/`: `guidelines.py` (delete/index), `chat.py`, `chunks.py`, `protocols.py` — `await` async-сервисов; чисто файловые обработчики (`list/get/get_file`) остаются `def`. Проверка: `uv run pytest tests/test_guidelines_api.py tests/test_guideline_delete.py tests/test_chunks_api.py tests/test_chat_api.py tests/test_protocols_api.py -q` зелёные.

## 4. Тестовые фикстуры и eval

- [x] 4.1 `tests/fakes.py` (`FakeEmbedder`) и `tests/conftest.py` (`memory_store` на `AsyncQdrantClient(":memory:")`) → async. Проверка: `uv run pytest -q` — весь набор зелёный.
- [x] 4.2 `eval/run.py` и `eval/dump_chunks.py`: `asyncio.to_thread(embedder.encode_query, ...)` → прямой `await`. Проверка: запуск eval без ошибок (`uv run python eval/run.py` на минимальном наборе или dry-run).

## 5. Интеграционная проверка

- [x] 5.1 Запустить `uv run smart-doctor`, `/health` → 200; прогнать сквозной сценарий: загрузка клинрека → индексация → чат с цитатами. Проверка: сценарий выполняется, ответы совпадают с прежним поведением.
