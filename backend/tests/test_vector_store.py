"""Проверки векторного хранилища: коллекция, размерность, запись и чтение чанков."""

from pathlib import Path
from uuid import uuid4

import pytest
from qdrant_client import AsyncQdrantClient, models

from app.config import DatabaseSettings, QdrantMode
from app.domain.chunk import Chunk, ChunkRect
from app.infrastructure.vector_store import ChunkVectorStore, VectorStoreError, create_client

GUIDELINE_ID = uuid4()


def _chunk(text: str, page: int = 3, extra_page: int | None = None) -> Chunk:
    """Чанк с прямоугольниками на одной или двух страницах."""
    rects = [ChunkRect(page=page, bbox=(72.0, 700.0, 500.0, 712.0))]
    if extra_page is not None:
        rects.append(ChunkRect(page=extra_page, bbox=(72.0, 100.0, 400.0, 180.0)))
    return Chunk(
        chunk_id=uuid4(),
        guideline_id=GUIDELINE_ID,
        guideline_version=1,
        section="2. Диагностика",
        text=text,
        chunk_index=0,
        page=rects[0].page,
        bbox=rects[0].bbox,
        rects=rects,
    )


async def test_local_client_uses_directory_not_network(tmp_path: Path) -> None:
    """Локальный режим создаёт каталог, а не пытается соединиться по строке пути."""
    settings = DatabaseSettings(qdrant_mode=QdrantMode.LOCAL, qdrant_local_path=tmp_path / "qdrant")

    client = create_client(settings)

    try:
        assert settings.qdrant_local_path.is_dir()
        assert await client.collection_exists("absent") is False
    finally:
        await client.close()


async def test_collection_name_contains_dimension(memory_store: ChunkVectorStore) -> None:
    """Имя коллекции включает размерность: разные модели не смешиваются."""
    assert memory_store.collection.endswith("__8")


async def test_dimension_mismatch_is_reported() -> None:
    """Расхождение размерности даёт явную ошибку, а не тихий мусор в поиске."""
    client = AsyncQdrantClient(":memory:")
    await client.create_collection(
        collection_name="mismatch__4",
        vectors_config=models.VectorParams(size=4, distance=models.Distance.COSINE),
    )
    store = ChunkVectorStore(client=client, collection="mismatch__4", dimension=8)

    with pytest.raises(VectorStoreError, match="4-dimensional"):
        await store.ensure_collection()


async def test_chunks_round_trip(memory_store: ChunkVectorStore) -> None:
    """Записанный чанк читается вместе с текстом, секцией и прямоугольниками."""
    chunk = _chunk("Измерение давления на обеих руках.", page=5, extra_page=6)
    vector = [0.1] * memory_store._dimension

    await memory_store.upsert([chunk], [vector])
    loaded = await memory_store.get(chunk.chunk_id)

    assert loaded is not None
    assert loaded.chunk_id == chunk.chunk_id
    assert loaded.text == chunk.text
    assert loaded.section == "2. Диагностика"
    assert [rect.page for rect in loaded.rects] == [5, 6]
    assert loaded.page == 5
    assert loaded.bbox == chunk.bbox


async def test_unknown_chunk_is_none(memory_store: ChunkVectorStore) -> None:
    """Неизвестный идентификатор не поднимает исключение."""
    assert await memory_store.get(uuid4()) is None


async def test_vectors_and_chunks_must_match(memory_store: ChunkVectorStore) -> None:
    """Число векторов обязано совпадать с числом чанков."""
    with pytest.raises(VectorStoreError, match="same length"):
        await memory_store.upsert([_chunk("текст")], [])


async def test_delete_guideline_removes_only_its_chunks(memory_store: ChunkVectorStore) -> None:
    """Перед повторной индексацией удаляются чанки только этого клинрека."""
    own = _chunk("свой чанк")
    other = _chunk("чужой чанк").model_copy(update={"guideline_id": uuid4()})
    await memory_store.upsert([own, other], [[0.1] * 8, [0.2] * 8])

    await memory_store.delete_guideline(GUIDELINE_ID)

    assert await memory_store.get(own.chunk_id) is None
    assert await memory_store.get(other.chunk_id) is not None


def _axis_vector(axis: int, dimension: int = 8) -> list[float]:
    """Единичный вектор по одной оси: косинус с ним даёт предсказуемый порядок."""
    vector = [0.0] * dimension
    vector[axis] = 1.0
    return vector


async def test_search_returns_chunks_of_selected_guidelines_only(
    memory_store: ChunkVectorStore,
) -> None:
    """Фрагменты невыбранного клинрека в результат не попадают, даже если ближе."""
    own = _chunk("свой чанк")
    other = _chunk("чужой чанк").model_copy(update={"guideline_id": uuid4()})
    await memory_store.upsert([own, other], [_axis_vector(0), _axis_vector(0)])

    found = await memory_store.search(_axis_vector(0), [GUIDELINE_ID], limit=5)

    assert [item.chunk.chunk_id for item in found] == [own.chunk_id]


async def test_search_orders_by_score(memory_store: ChunkVectorStore) -> None:
    """Порядок задаётся близостью, а не порядком записи."""
    far = _chunk("далёкий чанк")
    near = _chunk("близкий чанк")
    # Записываем намеренно в порядке «худший первым»
    await memory_store.upsert([far, near], [_axis_vector(1), _axis_vector(0)])

    found = await memory_store.search(_axis_vector(0), [GUIDELINE_ID], limit=5)

    assert [item.chunk.chunk_id for item in found] == [near.chunk_id, far.chunk_id]
    assert found[0].score > found[1].score


async def test_search_respects_limit(memory_store: ChunkVectorStore) -> None:
    """Число найденных фрагментов не превышает предела."""
    chunks = [_chunk(f"чанк {index}") for index in range(5)]
    await memory_store.upsert(chunks, [_axis_vector(index) for index in range(5)])

    assert len(await memory_store.search(_axis_vector(0), [GUIDELINE_ID], limit=2)) == 2


async def test_search_without_guidelines_returns_nothing(memory_store: ChunkVectorStore) -> None:
    """Пустой выбор документов — пустой результат, а не весь индекс."""
    await memory_store.upsert([_chunk("чанк")], [_axis_vector(0)])

    assert await memory_store.search(_axis_vector(0), [], limit=5) == []


async def test_search_on_closed_store_raises() -> None:
    """Недоступное хранилище поднимает VectorStoreError, а не пустой список."""
    client = AsyncQdrantClient(":memory:")
    store = ChunkVectorStore(client=client, collection="closed__8", dimension=8)
    await store.ensure_collection()
    await client.close()

    with pytest.raises(VectorStoreError, match="failed to search chunks"):
        await store.search(_axis_vector(0), [GUIDELINE_ID], limit=3)


async def test_build_drops_collections_of_other_dimensions(tmp_path: Path) -> None:
    """Коллекции той же базы с другой размерностью удаляются при сборке хранилища."""
    settings = DatabaseSettings(
        qdrant_mode=QdrantMode.LOCAL,
        qdrant_local_path=tmp_path / "qdrant",
        qdrant_collection="chunks",
    )
    client = create_client(settings)
    try:
        for name, size in (("chunks__8", 8), ("chunks__16", 16), ("other__16", 16)):
            await client.create_collection(
                collection_name=name,
                vectors_config=models.VectorParams(size=size, distance=models.Distance.COSINE),
            )
    finally:
        await client.close()

    store = await ChunkVectorStore.build(settings, 8)
    try:
        collections = (await store._client.get_collections()).collections
        names = {item.name for item in collections}
    finally:
        await store.close()

    assert "chunks__8" in names
    assert "chunks__16" not in names
    assert "other__16" in names
