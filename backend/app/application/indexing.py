"""Оркестрация индексации клинрека: текст → чанки → векторы → хранилище."""

import asyncio
import logging
from collections.abc import Awaitable, Callable, Iterator, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from app.application.guidelines import GuidelineService
from app.domain.chunk import Chunk
from app.domain.chunking import ChunkingParams, build_chunks
from app.domain.errors import (
    AppError,
    GuidelineNotFoundError,
    IndexingFailedError,
    IndexingInProgressError,
    MissingTextLayerError,
)
from app.domain.guideline import Guideline, GuidelineStatus
from app.domain.ports import Embedder, PdfReader, VectorStore

logger = logging.getLogger(__name__)
INTERRUPTED_MESSAGE = "индексация прервана перезапуском сервера"
STALE_MODEL_MESSAGE = "векторы посчитаны другой моделью — требуется переиндексация"
RECONCILE_LIMIT = 10_000
StoreFactory = Callable[[], Awaitable[VectorStore]]


@dataclass
class TokenCounter:
    """Счётчик израсходованных на индексацию токенов эмбеддингов."""

    value: int = 0

    def add(self, tokens: int) -> None:
        """Учесть токены успешно выполненного запроса."""
        self.value += max(0, tokens)


def reconcile_interrupted(guidelines: GuidelineService) -> list[UUID]:
    """Снять клинреки, зависшие в ``processing`` после перезапуска процесса."""
    interrupted: list[UUID] = []
    for guideline in guidelines.list(
        status=GuidelineStatus.PROCESSING, limit=RECONCILE_LIMIT, offset=0
    ):
        failed = guideline.model_copy(
            update={"status": GuidelineStatus.FAILED, "error": INTERRUPTED_MESSAGE}
        )
        guidelines.save(failed)
        interrupted.append(guideline.guideline_id)
    return interrupted


def reconcile_stale_model(guidelines: GuidelineService, model_id: str) -> list[UUID]:
    """Снять с `ready` клинреки, векторы которых посчитаны другой моделью."""
    stale: list[UUID] = []
    for guideline in guidelines.list(status=GuidelineStatus.READY, limit=RECONCILE_LIMIT, offset=0):
        if guideline.embedding_model == model_id:
            continue
        failed = guideline.model_copy(
            update={"status": GuidelineStatus.FAILED, "error": STALE_MODEL_MESSAGE}
        )
        guidelines.save(failed)
        stale.append(guideline.guideline_id)
    return stale


def _batches(items: Sequence[Chunk], size: int) -> Iterator[Sequence[Chunk]]:
    """Разбить чанки на порции для инференса."""
    for start in range(0, len(items), size):
        yield items[start : start + size]


class GuidelineIndexer:
    """Индексатор клинреков с одним рабочим слотом."""

    def __init__(
        self,
        store_factory: StoreFactory,
        embedder: Embedder,
        pdf_reader: PdfReader,
        params: ChunkingParams | None = None,
        batch_size: int = 16,
    ) -> None:
        self._store_factory = store_factory
        self._embedder = embedder
        self._pdf_reader = pdf_reader
        self._params = params or ChunkingParams()
        self._batch_size = max(1, batch_size)
        self._lock = asyncio.Lock()
        self._running: set[UUID] = set()

    def is_running(self, guideline_id: UUID) -> bool:
        """Идёт ли индексация этого клинрека прямо сейчас."""
        return guideline_id in self._running

    def mark_queued(self, guidelines: GuidelineService, guideline_id: UUID) -> Guideline:
        """Перевести клинрек в обработку, чтобы статус сменился сразу после запроса."""
        return self._update(
            guidelines, guidelines.get(guideline_id), status=GuidelineStatus.PROCESSING, error=None
        )

    async def index(self, guidelines: GuidelineService, guideline_id: UUID) -> Guideline:
        """Проиндексировать клинрек и вернуть его итоговые метаданные."""
        if guideline_id in self._running:
            raise IndexingInProgressError(guideline_id)
        self._running.add(guideline_id)
        try:
            async with self._lock:
                return await self._index(guidelines, guideline_id)
        finally:
            self._running.discard(guideline_id)

    async def _index(self, guidelines: GuidelineService, guideline_id: UUID) -> Guideline:
        """Полный прогон индексации."""
        try:
            guideline, pdf_path = guidelines.get_pdf(guideline_id)
        except GuidelineNotFoundError:
            logger.warning("Guideline %s disappeared before indexing", guideline_id)
            raise

        current = self._update(guidelines, guideline, status=GuidelineStatus.PROCESSING, error=None)
        tokens = TokenCounter()
        try:
            pages = await asyncio.to_thread(self._pdf_reader.read_pages, pdf_path)
            self._pdf_reader.ensure_text_layer(pages)
            chunks = build_chunks(pages, guideline.guideline_id, guideline.version, self._params)
            if not chunks:
                raise IndexingFailedError("из документа не удалось собрать ни одного фрагмента")

            current = self._update(guidelines, current, chunks_total=len(chunks), chunks_indexed=0)
            store = await self._store_factory()
            current = await self._store_guideline(guidelines, store, chunks, current, tokens)
        except MissingTextLayerError as exc:
            return self._fail(
                guidelines, current, f"в PDF нет текстового слоя: {exc}", tokens.value
            )
        except IndexingFailedError as exc:
            return self._fail(guidelines, current, str(exc), tokens.value)
        except AppError as exc:
            return self._fail(guidelines, current, str(exc), tokens.value)
        except Exception as exc:
            logger.exception("Unexpected indexing failure for %s", guideline_id)
            return self._fail(
                guidelines, current, f"непредвиденная ошибка индексации: {exc}", tokens.value
            )

        logger.info(
            "Guideline indexed: id=%s chunks=%d embedding_tokens=%d",
            guideline_id,
            len(chunks),
            tokens.value,
        )
        return self._update(
            guidelines,
            current,
            status=GuidelineStatus.READY,
            error=None,
            chunks_total=len(chunks),
            chunks_indexed=len(chunks),
            embedding_model=self._embedder.model_id,
            indexed_at=datetime.now(UTC),
        )

    async def _store_guideline(
        self,
        guidelines: GuidelineService,
        store: VectorStore,
        chunks: Sequence[Chunk],
        current: Guideline,
        tokens: TokenCounter,
    ) -> Guideline:
        """Записать чанки порциями, отмечая прогресс в манифесте."""
        await store.delete_guideline(current.guideline_id)
        indexed = 0
        for batch in _batches(chunks, self._batch_size):
            result = await self._embedder.encode_documents([chunk.text for chunk in batch])
            tokens.add(result.tokens)
            await store.upsert(batch, result.vectors)
            indexed += len(batch)
            current = self._update(guidelines, current, chunks_indexed=indexed)
        return current

    def _fail(
        self,
        guidelines: GuidelineService,
        guideline: Guideline,
        message: str,
        tokens: int = 0,
    ) -> Guideline:
        """Записать отказ индексации с причиной и стоимостью уже сделанной работы."""
        logger.warning(
            "Indexing failed for %s: %s (embedding_tokens=%d)",
            guideline.guideline_id,
            message,
            tokens,
        )
        return self._update(guidelines, guideline, status=GuidelineStatus.FAILED, error=message)

    def _update(
        self, guidelines: GuidelineService, guideline: Guideline, **changes: object
    ) -> Guideline:
        """Обновить метаданные клинрека и атомарно записать манифест."""
        updated = guideline.model_copy(update=changes)
        guidelines.save(updated)
        return updated
