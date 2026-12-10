from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Protocol, TypeVar
from uuid import UUID

from pydantic import BaseModel

from app.domain.chunk import Chunk
from app.domain.pdf import PageText

ModelT = TypeVar("ModelT", bound=BaseModel)


@dataclass(frozen=True)
class EmbeddingResult:
    """Векторы и стоимость запроса."""

    vectors: list[list[float]]
    tokens: int


class Embedder(Protocol):
    """Интерфейс эмбеддера: индексации и поиску нужен только он."""

    @property
    def dimension(self) -> int:
        """Размерность вектора."""
        ...

    @property
    def model_id(self) -> str:
        """Идентификатор модели: попадает в метаданные клинрека."""
        ...

    async def encode_documents(self, texts: Sequence[str]) -> EmbeddingResult:
        """Посчитать векторы фрагментов клинрека."""
        ...

    async def encode_query(self, text: str) -> list[float]:
        """Посчитать вектор поискового запроса."""
        ...

    async def aclose(self) -> None:
        """Освободить клиент."""
        ...


class ModelRole(StrEnum):
    """Зачем зовём модель: ответ и переписывание запроса стоят по-разному."""

    ANSWER = "answer"
    REWRITE = "rewrite"


class LLMClient(Protocol):
    """Интерфейс модели: сервисам нужны роль и схема ответа, а не провайдер."""

    def model_for(self, role: ModelRole) -> str:
        """Имя модели, которой будет выполнен вызов роли."""
        ...

    async def structured(
        self,
        system: str,
        human: str,
        schema: type[ModelT],
        *,
        role: ModelRole = ModelRole.ANSWER,
    ) -> ModelT:
        """Получить ответ, соответствующий схеме."""
        ...


@dataclass(frozen=True)
class ScoredChunk:
    """Найденный фрагмент вместе с близостью к запросу."""

    chunk: Chunk
    score: float


class VectorStore(Protocol):
    """Хранилище чанков: поиск, чтение, запись и удаление."""

    async def search(
        self, vector: Sequence[float], guideline_ids: Sequence[UUID], limit: int
    ) -> list[ScoredChunk]:
        """Найти ближайшие фрагменты среди указанных клинреков."""
        ...

    async def get(self, chunk_id: UUID) -> Chunk | None:
        """Прочитать чанк по идентификатору."""
        ...

    async def upsert(self, chunks: Sequence[Chunk], vectors: Sequence[Sequence[float]]) -> None:
        """Записать чанки вместе с векторами."""
        ...

    async def delete_guideline(self, guideline_id: UUID) -> None:
        """Убрать чанки клинрека."""
        ...

    async def close(self) -> None:
        """Освободить хранилище."""
        ...


class PdfReader(Protocol):
    """Чтение страниц PDF: текст и геометрия."""

    def read_pages(self, path: Path) -> list[PageText]:
        """Прочитать все страницы PDF."""
        ...

    def ensure_text_layer(self, pages: Sequence[PageText]) -> None:
        """Проверить, что в PDF есть текстовый слой."""
        ...
