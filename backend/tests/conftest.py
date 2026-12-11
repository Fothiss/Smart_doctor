"""Общие фикстуры тестов."""

from collections.abc import AsyncIterator, Callable
from pathlib import Path

import pytest
from fakes import FakeEmbedder, FakeThreadStore
from qdrant_client import AsyncQdrantClient

from app.application.guidelines import GuidelineService
from app.config import (
    BackendSettings,
    ChatSettings,
    DatabaseSettings,
    EmbeddingSettings,
    LLMSettings,
    QdrantMode,
    Settings,
    TracingSettings,
)
from app.infrastructure.vector_store import ChunkVectorStore

PDF_BYTES = b"%PDF-1.7\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF\n"

DATA_DIR = Path(__file__).resolve().parent / "data"
"""Каталог с настоящими PDF для тестов извлечения и чанкинга."""

FAKE_DIMENSION = 8
"""Размерность подменённого эмбеддера: настоящие 2048 в тестах не нужны."""

ChunkStream = Callable[..., AsyncIterator[bytes]]


@pytest.fixture
def pdf_bytes() -> bytes:
    """Минимальный файл с сигнатурой PDF."""
    return PDF_BYTES


@pytest.fixture
def guidelines_dir(tmp_path: Path) -> Path:
    """Пустой каталог хранилища клинреков."""
    return tmp_path / "guidelines"


@pytest.fixture
def service(guidelines_dir: Path) -> GuidelineService:
    """Сервис клинреков с лимитом загрузки 1 МБ."""
    return GuidelineService(guidelines_dir, max_upload_size_bytes=1024 * 1024)


@pytest.fixture
def stream() -> Callable[..., AsyncIterator[bytes]]:
    """Собрать асинхронный поток чанков из переданных кусков."""

    def _stream(*parts: bytes) -> AsyncIterator[bytes]:
        async def _generate() -> AsyncIterator[bytes]:
            for part in parts:
                yield part

        return _generate()

    return _stream


@pytest.fixture(scope="session")
def mini_pdf() -> Path:
    """Настоящий PDF из четырёх страниц: титул, оглавление, текст, поворот."""
    return DATA_DIR / "mini.pdf"


@pytest.fixture(scope="session")
def scanned_pdf() -> Path:
    """PDF без текстового слоя: две страницы без символов."""
    return DATA_DIR / "scanned.pdf"


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    """Настройки, изолированные в каталоге теста."""
    return Settings(
        backend=BackendSettings(storage_dir=tmp_path / "storage", max_upload_size_mb=5),
        database=DatabaseSettings(
            database_url=None,
            qdrant_mode=QdrantMode.LOCAL,
            qdrant_local_path=tmp_path / "qdrant",
        ),
        llm=LLMSettings(),
        chat=ChatSettings(),
        embedding=EmbeddingSettings(dimension=FAKE_DIMENSION),
        tracing=TracingSettings(),
    )


@pytest.fixture
def thread_store() -> FakeThreadStore:
    """Хранилище тредов в памяти: настоящий PostgreSQL тестам не нужен."""
    return FakeThreadStore()


@pytest.fixture
def fake_embedder() -> FakeEmbedder:
    """Подменённый эмбеддер фиксированной размерности."""
    return FakeEmbedder(dimension=FAKE_DIMENSION)


@pytest.fixture
async def memory_store(fake_embedder: FakeEmbedder) -> ChunkVectorStore:
    """Векторное хранилище в памяти: каталог не занимается и блокировка не мешает."""
    store = ChunkVectorStore(
        client=AsyncQdrantClient(":memory:"),
        collection=f"test_chunks__{fake_embedder.dimension}",
        dimension=fake_embedder.dimension,
    )
    await store.ensure_collection()
    return store
