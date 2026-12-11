"""Подмены внешних систем для тестов.

Внешний сервис эмбеддингов в тестах не нужен: индексации достаточно детерминированного
вектора нужной размерности.
"""

from collections.abc import Sequence
from hashlib import sha1
from typing import Any
from uuid import UUID

from langgraph.checkpoint.memory import InMemorySaver
from pydantic import BaseModel

from app.infrastructure.embeddings import EmbeddingResult
from app.infrastructure.llm import ModelRole
from app.infrastructure.vector_store import ScoredChunk, VectorStoreError

TOKENS_PER_TEXT = 7
"""Столько «токенов» фейковый эмбеддер приписывает каждому тексту."""


class FakeEmbedder:
    """Детерминированный эмбеддер: одинаковый текст даёт одинаковый вектор."""

    def __init__(self, dimension: int = 8, model_id: str = "fake-embedder") -> None:
        self._dimension = dimension
        self._model_id = model_id
        self.document_calls: list[list[str]] = []
        self.query_calls: list[str] = []
        self.tokens_spent = 0

    @property
    def dimension(self) -> int:
        """Размерность вектора."""
        return self._dimension

    @property
    def model_id(self) -> str:
        """Идентификатор модели для метаданных."""
        return self._model_id

    def _vector(self, text: str) -> list[float]:
        """Вектор из хеша текста: воспроизводимо и без внешних зависимостей."""
        digest = sha1(text.encode("utf-8")).digest()
        return [round(digest[index % len(digest)] / 255, 4) for index in range(self._dimension)]

    async def encode_documents(self, texts: Sequence[str]) -> EmbeddingResult:
        """Кодировать документы, запомнить вызов и накопить «токены»."""
        self.document_calls.append(list(texts))
        tokens = TOKENS_PER_TEXT * len(texts)
        self.tokens_spent += tokens
        return EmbeddingResult(vectors=[self._vector(text) for text in texts], tokens=tokens)

    async def encode_query(self, text: str) -> list[float]:
        """Кодировать запрос и запомнить вызов."""
        self.query_calls.append(text)
        self.tokens_spent += TOKENS_PER_TEXT
        return self._vector(text)

    async def aclose(self) -> None:
        """Освобождать нечего: клиента нет."""


class FakeChunkStore:
    """Подмена векторного хранилища для проверок удаления клинрека."""

    def __init__(self, *, fail: bool = False) -> None:
        self.deleted: list[UUID] = []
        self._fail = fail

    async def delete_guideline(self, guideline_id: UUID) -> None:
        """Запомнить удаление или отказать, если хранилище «недоступно»."""
        if self._fail:
            raise VectorStoreError("vector store is unavailable")
        self.deleted.append(guideline_id)


class FakeSearchStore:
    """Подмена поиска: отдаёт заранее заданные результаты и помнит запросы."""

    def __init__(self, results: Sequence["ScoredChunk"] = ()) -> None:
        self.results = list(results)
        self.calls: list[tuple[list[UUID], int]] = []

    async def search(
        self, vector: Sequence[float], guideline_ids: Sequence[UUID], limit: int
    ) -> list["ScoredChunk"]:
        """Запомнить аргументы поиска и вернуть ближайшие результаты."""
        self.calls.append((list(guideline_ids), limit))
        return self.results[:limit]


class FakeThreadStore:
    """Подмена хранилища тредов: чекпоинтер живёт в памяти теста."""

    def __init__(self) -> None:
        self.saver = InMemorySaver()
        self.setup_calls = 0
        self.closed = False

    async def setup(self) -> None:
        """Запомнить подготовку: таблиц в памяти нет, но вызов важен."""
        self.setup_calls += 1

    async def close(self) -> None:
        """Запомнить закрытие."""
        self.closed = True


class FakeLLM:
    """Подмена модели: отдаёт заранее заданные ответы и помнит запросы.

    Ответы расходуются по одному; исключение в очереди поднимается как есть — так
    проверяется обработка отказов провайдера.
    """

    def __init__(self, *responses: BaseModel | BaseException) -> None:
        self.responses = list(responses)
        self.calls: list[tuple[str, str, type[BaseModel], str]] = []

    def model_for(self, role: ModelRole) -> str:
        """Имя «модели» для роли: в тестах оно лишь отражает роль."""
        return f"fake-{role}"

    async def structured(
        self,
        system: str,
        human: str,
        schema: type[BaseModel],
        *,
        role: ModelRole = ModelRole.ANSWER,
    ) -> Any:
        """Вернуть следующий заготовленный ответ."""
        self.calls.append((system, human, schema, role))
        if not self.responses:
            raise AssertionError("fake LLM ran out of responses")
        response = self.responses.pop(0)
        if isinstance(response, BaseException):
            raise response
        return response
