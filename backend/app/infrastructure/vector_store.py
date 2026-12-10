"""Векторное хранилище чанков на Qdrant."""

import logging
from collections.abc import Sequence
from uuid import UUID

from qdrant_client import AsyncQdrantClient, models

from app.config.database import DatabaseSettings, QdrantMode
from app.domain.chunk import Chunk
from app.domain.ports import ScoredChunk
from app.infrastructure.errors import VectorStoreError

logger = logging.getLogger(__name__)


def create_client(settings: DatabaseSettings) -> AsyncQdrantClient:
    """Собрать клиент Qdrant по режиму из настроек."""
    if settings.qdrant_mode is QdrantMode.SERVER:
        return AsyncQdrantClient(url=settings.qdrant_url)
    settings.qdrant_local_path.mkdir(parents=True, exist_ok=True)
    return AsyncQdrantClient(path=str(settings.qdrant_local_path))


def _vector_size(info: object) -> int:
    """Достать размерность вектора из описания коллекции."""
    vectors = getattr(getattr(getattr(info, "config", None), "params", None), "vectors", None)
    size = getattr(vectors, "size", None)
    if size is None and isinstance(vectors, dict):
        first = next(iter(vectors.values()), None)
        size = getattr(first, "size", None)
    if not isinstance(size, int):
        raise VectorStoreError("cannot determine collection vector size")
    return size


class ChunkVectorStore:
    """Чанки в Qdrant: запись, чтение по идентификатору, сверка размерности."""

    def __init__(self, client: AsyncQdrantClient, collection: str, dimension: int) -> None:
        self._client = client
        self._collection = collection
        self._dimension = dimension

    @property
    def collection(self) -> str:
        """Имя коллекции с размерностью."""
        return self._collection

    @classmethod
    async def build(cls, settings: DatabaseSettings, dimension: int) -> "ChunkVectorStore":
        """Собрать хранилище и убедиться, что коллекция готова к работе."""
        store = cls(
            client=create_client(settings),
            collection=f"{settings.qdrant_collection}__{dimension}",
            dimension=dimension,
        )
        await store.ensure_collection()
        await store.drop_foreign_dimensions(settings.qdrant_collection)
        return store

    async def ensure_collection(self) -> None:
        """Создать коллекцию или сверить размерность существующей."""
        try:
            if not await self._client.collection_exists(self._collection):
                await self._client.create_collection(
                    collection_name=self._collection,
                    vectors_config=models.VectorParams(
                        size=self._dimension, distance=models.Distance.COSINE
                    ),
                )
                return
            size = _vector_size(await self._client.get_collection(self._collection))
        except VectorStoreError:
            raise
        except Exception as exc:
            raise VectorStoreError(f"vector store is unavailable: {exc}") from exc
        if size != self._dimension:
            raise VectorStoreError(
                f"collection {self._collection} stores {size}-dimensional vectors, "
                f"but the model produces {self._dimension}"
            )

    async def drop_foreign_dimensions(self, base: str) -> list[str]:
        """Удалить коллекции той же базы с другой размерностью."""
        current = f"{base}__{self._dimension}"
        prefix = f"{base}__"
        dropped: list[str] = []
        try:
            collections = (await self._client.get_collections()).collections
            names = [item.name for item in collections]
            dropped = [name for name in names if name.startswith(prefix) and name != current]
            for name in dropped:
                await self._client.delete_collection(name)
        except Exception as exc:
            raise VectorStoreError(f"failed to drop stale collections: {exc}") from exc
        if dropped:
            logger.info("Dropped vector collections of other dimensions: %s", ", ".join(dropped))
        return dropped

    async def upsert(self, chunks: Sequence[Chunk], vectors: Sequence[Sequence[float]]) -> None:
        """Записать чанки вместе с их векторами."""
        if len(chunks) != len(vectors):
            raise VectorStoreError("chunks and vectors must have the same length")
        if not chunks:
            return
        points = [
            models.PointStruct(
                id=str(chunk.chunk_id),
                vector=list(vector),
                payload=chunk.model_dump(mode="json"),
            )
            for chunk, vector in zip(chunks, vectors, strict=True)
        ]
        try:
            await self._client.upsert(collection_name=self._collection, points=points)
        except Exception as exc:
            raise VectorStoreError(f"failed to write chunks: {exc}") from exc

    async def delete_guideline(self, guideline_id: UUID) -> None:
        """Убрать чанки клинрека перед повторной индексацией."""
        try:
            await self._client.delete(
                collection_name=self._collection,
                points_selector=models.Filter(
                    must=[
                        models.FieldCondition(
                            key="guideline_id",
                            match=models.MatchValue(value=str(guideline_id)),
                        )
                    ]
                ),
            )
        except Exception as exc:
            raise VectorStoreError(f"failed to delete chunks: {exc}") from exc

    async def search(
        self, vector: Sequence[float], guideline_ids: Sequence[UUID], limit: int
    ) -> list[ScoredChunk]:
        """Найти ближайшие фрагменты только среди указанных клинреков."""
        if not guideline_ids:
            return []
        selected = [str(guideline_id) for guideline_id in guideline_ids]
        query_filter = models.Filter(
            must=[
                models.FieldCondition(
                    key="guideline_id",
                    match=models.MatchAny(any=selected),
                )
            ]
        )
        try:
            response = await self._client.query_points(
                collection_name=self._collection,
                query=list(vector),
                query_filter=query_filter,
                limit=max(1, limit),
                with_payload=True,
                with_vectors=False,
            )
            points = response.points
        except Exception as exc:
            raise VectorStoreError(f"failed to search chunks: {exc}") from exc

        found = [
            ScoredChunk(chunk=Chunk.model_validate(point.payload or {}), score=float(point.score))
            for point in points
        ]
        # Порядок задаёт сервер, но контракт поиска от него зависеть не должен
        found.sort(key=lambda item: item.score, reverse=True)
        return found

    async def get(self, chunk_id: UUID) -> Chunk | None:
        """Прочитать чанк по идентификатору: текст, секцию и прямоугольники."""
        try:
            records = await self._client.retrieve(
                collection_name=self._collection,
                ids=[str(chunk_id)],
                with_payload=True,
                with_vectors=False,
            )
        except Exception as exc:
            raise VectorStoreError(f"failed to read chunk: {exc}") from exc
        if not records:
            return None
        payload = records[0].payload or {}
        return Chunk.model_validate(payload)

    async def close(self) -> None:
        """Освободить хранилище: локальный режим держит каталог заблокированным."""
        await self._client.close()
