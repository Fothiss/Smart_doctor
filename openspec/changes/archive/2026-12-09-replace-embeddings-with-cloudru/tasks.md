# Tasks

## 1. Параметры нового API и зависимость

- [x] 1.1 Прогнать пробный вызов по образцу `test_emb.py` и зафиксировать факты: длина вектора,
  приём массива из 8/32/128 строк, поля `data[].index`, `usage`, `model` в ответе, латентность на
  чанк 800 символов, код ответа на неверный ключ. Проверка: значения записаны в задаче, из них
  обновлены `EMBEDDING_DIM`, `EMBEDDING_BATCH_SIZE` и правило сверки `model`. — Результат: 2048
  измерений, `index` и `model` возвращаются и `model` повторяет запрошенный id, `usage.prompt_tokens`
  = `usage.total_tokens`, 32 строки приняты (~7 мс на элемент), неверный ключ — `400` с сообщением
  «invalid api key», отсутствующая модель — `404`; дефолты 2048/32 подтверждены.
- [x] 1.2 Добавить `openai` в зависимости (`uv add openai`) и синхронизировать окружение.
  Проверка: `python -c "import openai, openai.types"` в `backend/.venv`; `openai` есть в
  `pyproject.toml` и `uv.lock`; `pytest -v` зелёный на текущем коде. — Результат: `openai 2.x` в
  зависимостях и `uv.lock`, `286 passed`, `ruff` чистый.

## 2. Отдельный домен настроек эмбеддингов

- [x] 2.1 Переписать `app/config/embedding.py`: `EmbeddingSettings(BaseEnvSettings)` с плоскими
  полями `model_id`, `dimension`, `batch_size`, `query_instruction`, `api_key` (`SecretStr`),
  `base_url`, `timeout`, `max_retries`; валидатор непустой инструкции; `build_query` собирает
  `Instruct: {инструкция}\nQuery: {текст}`; наследство `GigaChatSettings` и `query_template`
  удалены. Проверка: `EmbeddingSettings()` без окружения даёт модель
  `ai-sage/Giga-Embeddings-instruct-3B`, размерность 2048, адрес
  `https://foundation-models.api.cloud.ru/v1`. — Результат: домен самостоятельный, дефолты сверены
  тестом `test_embedding_defaults_target_cloudru_model`.
- [x] 2.2 Привести в соответствие `app/config/__init__.py` и докстринг `app/config/gigachat.py`
  (ключ и TLS относятся к чату), обновить блок эмбеддингов в `.env.example`: `CLOUD_API_KEY`,
  `EMBEDDING_MODEL`, `EMBEDDING_DIM=2048`, `EMBEDDING_QUERY_INSTRUCTION`, `EMBEDDING_BASE_URL`,
  `EMBEDDING_TIMEOUT`, `EMBEDDING_MAX_RETRIES`; `EMBEDDING_QUERY_TEMPLATE` удалена. Проверка:
  `pytest tests/test_settings.py -k "env_example or documented"` и `grep -rn "EMBEDDING_QUERY_TEMPLATE"`
  пуст. — Результат: обе проверки `.env.example` зелёные, старая переменная не упоминается.
- [x] 2.3 Обновить `tests/test_settings.py`: дефолты нового домена, `build_query` добавляет ровно
  один префикс, пустая инструкция отвергается, ключ не попадает в `repr`; удалить тест общего
  `GIGACHAT_TOKEN`, а проверку общих алиасов оставить без требования, чтобы общая переменная была.
  Проверка: `pytest tests/test_settings.py` зелёный. — Результат: домены разведены, тест на общий
  ключ заменён тестом на собственный `CLOUD_API_KEY`.

## 3. Клиент на cloud.ru

- [x] 3.1 Переписать `app/clients/embeddings.py`: `CloudRuEmbedder` на `OpenAI(base_url, api_key,
  timeout, max_retries)`, ленивое создание клиента и проверка `CLOUD_API_KEY` при первом обращении,
  маппинг ошибок (`401/403` и `400` с «invalid api key» → `EmbeddingAuthError`, `429`/`5xx` →
  «unavailable», прочие статусы, таймаут, сеть), сохранённые проверки порядка по `index`,
  идентичности модели, размерности, пустого текста и токенов из `usage`; `build_embedder` отдаёт
  `CloudRuEmbedder`. Проверка: импорт модуля без ключа не падает, а `encode_documents` даёт
  `EmbeddingAuthError` с упоминанием `CLOUD_API_KEY`; тексты в причинах отказа отсутствуют.
- [x] 3.2 Переписать `tests/test_embeddings.py` на подменённый `client.embeddings.create`: порядок
  векторов по `index`, токены из `usage`, один префикс у запроса и ни одного у документов, пустой
  текст до запроса, отсутствующий и повторный `index`, чужая модель, чужая размерность, `401`, `403`,
  `429`, `5xx`, `400`, `400` с «invalid api key», таймаут, сеть, отсутствие ключа, тело ответа не
  попадает в причину. Проверка: `pytest tests/test_embeddings.py` зелёный. — Результат: 20 тестов,
  все проходят.
- [x] 3.3 Обновить `tests/conftest.py` (комментарий про размерность) и `tests/test_chat_api.py`
  (причина отказа эмбеддингов называет `CLOUD_API_KEY`, манифест содержит текущую модель).
  Проверка: `pytest tests/test_chat_api.py` зелёный.

## 4. Удаление векторов чужой модели

- [x] 4.1 Добавить в `app/clients/vector_store.py` удаление коллекций той же базы с другой
  размерностью при `ChunkVectorStore.build`, с записью имён в журнал. Проверка: новый тест в
  `tests/test_vector_store.py` на временном каталоге: коллекции `chunks__8` и `chunks__16` → после
  сборки с размерностью 8 остаётся только `chunks__8`, коллекция другой базы не тронута. —
  Результат: `test_build_drops_collections_of_other_dimensions` зелёный.
- [x] 4.2 Добавить в `app/services/indexing.py` реконсиляцию чужой модели: клинреки со статусом
  `ready` и `embedding_model`, отличным от настроенного, переводятся в `failed` с причиной о
  переиндексации; вызвать из `Runtime.start`. Проверка: тест: `ready` с чужой моделью → `failed` с
  причиной; `ready` с текущей моделью не меняется; `processing` обрабатывается прежней
  реконсиляцией. — Результат: `reconcile_stale_model` и два теста в `tests/test_indexing.py`.
- [x] 4.3 Обновить докстринги `app/runtime.py` (провайдер, порядок реконсиляции). Проверка:
  `ruff check .` без замечаний.

## 5. Документация

- [x] 5.1 Обновить `AGENTS.md` и `backend/README.md`: провайдер cloud.ru, модель
  `ai-sage/Giga-Embeddings-instruct-3B`, размерность 2048, свой ключ `CLOUD_API_KEY`, формат
  инструкции, требование переиндексации после смены модели, стоимость. Проверка:
  `grep -rn "EmbeddingsGigaR\|GIGACHAT_TOKEN" AGENTS.md backend/README.md` не упоминает эмбеддинги. —
  Результат: обе ссылки на старую модель убраны, `GIGACHAT_TOKEN` описан как ключ чата.

## 6. Проверка на живом контуре

- [x] 6.1 Запустить бэкенд с `CLOUD_API_KEY`: `/health` отвечает, создана коллекция
  `guideline_chunks__2048`, коллекция `guideline_chunks__2560` удалена, клинреки со старой моделью
  в статусе `failed` с причиной о переиндексации. Проверка: `GET /api/guidelines` и каталог
  `backend/storage/qdrant`. — Результат: прогон на временном хранилище: `/health` 200, манифест
  `ready` со старой моделью стал `failed`, после индексации в хранилище осталась только
  `guideline_chunks__2048`.
- [x] 6.2 Переиндексировать клинреки по одному: статус `ready`, `embedding_model` — новая модель,
  `chunks_indexed` равен `chunks_total`, в журнале есть `embedding_tokens`; `GET /api/chunks/{id}`
  открывается, вопрос в чате возвращает ответ со ссылкой на фрагмент. Проверка: перечисленные
  ответы API и журнал сервера. — Результат: клинрек «Гипертензия» проиндексирован заново (427/427,
  модель `ai-sage/Giga-Embeddings-instruct-3B`); `GET /api/chunks/{id}` — `200`, страница 9, два
  прямоугольника; `POST /api/chat/ask` — `200`, `answered`, цитата ссылается на существующий
  `chunk_id`.
- [x] 6.3 Снять метрики: `python eval/run.py --name cloudru --baseline b6`, при необходимости
  сравнить 2–3 формулировки инструкции через `--replay`. Проверка: новый отчёт
  `backend/eval/reports/cloudru.json` с `embedding_model` новой модели, старые отчёты не изменены. —
  Результат: два отчёта — `cloudru.json` (промпт `a`, baseline `a4`: 14/16, MRR 0.865) и
  `cloudru-b.json` (промпт `b`, baseline `b6`: 12/16, MRR 0.812); старые отчёты не тронуты.
  Разметка перепривязана к текущему индексу: `chunk_dump.json` пересобран, 21 ожидаемый `chunk_id`
  сопоставлен по тексту один в один, `guideline_id` в `cases.toml` заменён, `--check` зелёный.
- [x] 6.4 Дописать в `EVAL.md` раздел о новой модели: цифры отчёта, стоимость и латентность поиска,
  оговорка о несравнимости шкал с `b6`. Проверка: раздел ссылается на `reports/cloudru.json`. —
  Результат: строки `cloudru`/`cloudru-b` в таблице результатов и раздел «Эксперимент смены
  провайдера эмбеддингов», включая другой масштаб близости для `CHAT_MIN_SCORE`.
- [x] 6.5 Финальный прогон: `pytest -v`, `ruff check .`, отказ провайдера с неверным ключом даёт
  `failed` при индексации и `502` в чате. Проверка: обе команды зелёные, отказы воспроизведены. —
  Результат: `286 passed`, `ruff` чистый, неверный ключ живым вызовом классифицирован как
  `EmbeddingAuthError`, отказ на эндпоинтах закрыт тестами `test_chat_api` и `test_indexing`.

## Workflow follow-up

- После реализации заархивировать завершённые изменения `replace-embeddings-with-gigachat` и
  `add-chat-golden-set-eval`, затем это.
- Подбор `CHAT_MIN_SCORE` и `CHAT_TOP_K` под новую шкалу оценок — отдельным изменением по отчёту
  `cloudru`.
