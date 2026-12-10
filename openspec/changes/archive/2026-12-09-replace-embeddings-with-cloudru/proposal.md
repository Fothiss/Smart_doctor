# Proposal

## Why

Эмбеддинги на GigaChat API (`EmbeddingsGigaR`) текущим клиентом больше не работают: без них не
индексируются клинреки и не ищутся фрагменты в чате. cloud.ru Foundation Models отдаёт модель
`ai-sage/Giga-Embeddings-instruct-3B` по OpenAI-совместимому API с ключом `CLOUD_API_KEY`, и она
покрывает ту же задачу — векторы чанков и поискового запроса.

## What Changes

- Клиент эмбеддингов переезжает на OpenAI-совместимый API cloud.ru
  (`https://foundation-models.api.cloud.ru/v1`, SDK `openai`). **BREAKING**: размерность вектора
  2560 → 2048, поэтому меняется коллекция Qdrant (`guideline_chunks__2048`) и требуется
  переиндексация всех клинреков.
- `EmbeddingSettings` перестаёт наследовать `GigaChatSettings` и объявляется от `BaseEnvSettings`:
  у эмбеддингов свой ключ `CLOUD_API_KEY`, адрес, таймаут и повторы. Чат остаётся на GigaChat и
  `GIGACHAT_TOKEN` — общих переменных у доменов больше нет.
- Формат поискового запроса — `Instruct: <инструкция>` плюс `Query: <текст>`, как обучалась модель.
  `EMBEDDING_QUERY_TEMPLATE` заменяется на `EMBEDDING_QUERY_INSTRUCTION`: перевод строки в
  однострочной переменной окружения не задать, а без него формат ломается молча.
- Смена модели не оставляет мусора: коллекции той же базы с другой размерностью удаляются при
  сборке хранилища, а клинреки со статусом `ready` и чужой моделью переводятся в `failed` с
  причиной «требуется переиндексация» — иначе их метаданные обещали бы поиск, которого нет.
- Контракты не меняются: протокол `Embedder`, поля `Guideline`, коды ответов эндпоинтов и
  отображение отказов остаются прежними. Фронтенд печатает `embedding_model` строкой — правок нет.

## Capabilities

### New Capabilities

Нет. Провайдер эмбеддингов — деталь реализации, а не новая возможность системы.

### Modified Capabilities

- `guideline-ingestion`: добавляется требование о смене модели эмбеддингов — чужие векторы
  удаляются из хранилища, а клинрек с векторами другой модели не остаётся `ready`.

## Impact

- **Код**: `backend/app/clients/embeddings.py` (переписан), `backend/app/config/embedding.py`
  (отдельный домен), `backend/app/clients/vector_store.py` (удаление чужих коллекций),
  `backend/app/services/indexing.py` (реконсиляция чужой модели), `backend/app/runtime.py`,
  `backend/app/config/gigachat.py` (докстринг: ключ только для чата), `backend/app/config/__init__.py`.
- **Зависимости**: `backend/pyproject.toml`, `backend/uv.lock` — плюс `openai`.
- **Данные**: новая коллекция `guideline_chunks__2048`; `guideline_chunks__2560` удаляется кодом.
  Идентификаторы чанков не зависят от модели, поэтому ссылки в ранее выданных отчётах остаются
  рабочими, а тексты чанков не меняются.
- **Тесты**: `backend/tests/test_embeddings.py` (переписан), `backend/tests/test_settings.py`,
  `backend/tests/conftest.py`, `backend/tests/test_chat_api.py`, новые тесты удаления чужих
  коллекций и реконсиляции модели.
- **Конфигурация и документация**: `.env.example`, `AGENTS.md`, `backend/README.md`, `EVAL.md`.
- **Eval**: код `backend/eval/run.py` не меняется (эмбеддер собирается фабрикой); метрики снимаются
  новым отчётом под другим `--name`, а разметка перепривязывается к текущему индексу —
  `eval/chunk_dump.json`, `eval/chunk_dump.md` и `eval/cases.toml`.
- **Вне области**: перевод чата на cloud.ru, подбор `CHAT_TOP_K`/`CHAT_MIN_SCORE` под новую шкалу
  оценок, поддержка двух провайдеров эмбеддингов одновременно, архивация завершённых изменений
  `replace-embeddings-with-gigachat` и `add-chat-golden-set-eval`.
