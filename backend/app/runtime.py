"""Сборка долгоживущих зависимостей приложения."""

import logging
from uuid import UUID

from app.application.chat import ChatService
from app.application.chat_graph import ChatGraph
from app.application.guidelines import GuidelineService
from app.application.indexing import (
    GuidelineIndexer,
    IndexingInProgressError,
    reconcile_interrupted,
    reconcile_stale_model,
)
from app.application.query_rewrite import QueryRewriter
from app.application.retrieval import RetrievalService
from app.config import Settings
from app.domain.chunking import ChunkingParams
from app.domain.ports import Embedder, LLMClient, VectorStore
from app.infrastructure.checkpoint import PostgresThreadStore, build_thread_store
from app.infrastructure.embeddings import build_embedder
from app.infrastructure.llm import build_llm_client
from app.infrastructure.pdf_text import PdfplumberReader
from app.infrastructure.tracing import TracedRetrieval
from app.infrastructure.vector_store import ChunkVectorStore, VectorStoreError

logger = logging.getLogger(__name__)


class Runtime:
    """Клиенты и сервисы, живущие столько же, сколько процесс."""

    def __init__(
        self,
        settings: Settings,
        embedder: Embedder | None = None,
        store: VectorStore | None = None,
        llm: LLMClient | None = None,
        thread_store: PostgresThreadStore | None = None,
    ) -> None:
        self.settings = settings
        self.guidelines = GuidelineService(
            guidelines_dir=settings.backend.guidelines_dir,
            max_upload_size_bytes=settings.backend.max_upload_size_bytes,
        )
        self._embedder = embedder
        self._store = store
        self._indexer: GuidelineIndexer | None = None
        self._llm = llm
        self._thread_store = thread_store
        self._chat: ChatService | None = None

    @property
    def embedder(self) -> Embedder:
        """Эмбеддер: клиент cloud.ru создаётся при первом обращении, а не на старте."""
        if self._embedder is None:
            self._embedder = build_embedder(self.settings.embedding)
        return self._embedder

    async def store(self) -> VectorStore:
        """Векторное хранилище: коллекция проверяется при сборке."""
        if self._store is None:
            self._store = await ChunkVectorStore.build(
                self.settings.database, self.settings.embedding.dimension
            )
        return self._store

    @property
    def llm(self) -> LLMClient:
        """Клиент LLM: создаётся при первом вопросе, ключ не нужен остальным экранам."""
        if self._llm is None:
            self._llm = build_llm_client(self.settings.llm)
        return self._llm

    async def thread_store(self) -> PostgresThreadStore:
        """Хранилище тредов: открывается при первом вопросе, а не на старте."""
        if self._thread_store is None:
            self._thread_store = await build_thread_store(self.settings.database)
        return self._thread_store

    async def chat_service(self) -> ChatService:
        """Сервис чата: граф с чекпоинтером собирается один раз на процесс."""
        if self._chat is None:
            chat = self.settings.chat
            retrieval = RetrievalService(
                self.embedder,
                await self.store(),
                top_k=chat.top_k,
                max_context_chars=chat.max_context_chars,
                min_score=chat.min_score,
            )
            graph = ChatGraph(
                guidelines=self.guidelines,
                rewriter=QueryRewriter(self.llm, window=chat.history_window),
                retrieval=TracedRetrieval(retrieval),
                llm=self.llm,
                settings=chat,
            ).compile((await self.thread_store()).saver)
            self._chat = ChatService(graph)
        return self._chat

    @property
    def indexer(self) -> GuidelineIndexer:
        """Индексатор с одним рабочим слотом."""
        if self._indexer is None:
            backend = self.settings.backend
            self._indexer = GuidelineIndexer(
                store_factory=self.store,
                embedder=self.embedder,
                pdf_reader=PdfplumberReader(),
                params=ChunkingParams(
                    target_chars=backend.chunk_target_chars,
                    min_chars=backend.chunk_min_chars,
                    max_chars=backend.chunk_max_chars,
                    overlap_chars=backend.chunk_overlap_chars,
                ),
                batch_size=self.settings.embedding.batch_size,
            )
        return self._indexer

    def start(self) -> None:
        """Снять зависшие индексации и клинреки с несовместимыми векторами."""
        interrupted: list[UUID] = reconcile_interrupted(self.guidelines)
        if interrupted:
            logger.info("Marked %d interrupted ingestions as failed", len(interrupted))
        stale: list[UUID] = reconcile_stale_model(self.guidelines, self.settings.embedding.model_id)
        if stale:
            logger.info("Marked %d guidelines with stale embeddings as failed", len(stale))

    def is_indexing(self, guideline_id: UUID) -> bool:
        """Идёт ли индексация клинрека."""
        return self._indexer is not None and self._indexer.is_running(guideline_id)

    async def delete_guideline(self, guideline_id: UUID) -> None:
        """Удалить клинрек целиком: сначала чанки, затем файлы."""
        if self.is_indexing(guideline_id):
            raise IndexingInProgressError(guideline_id)
        self.guidelines.get(guideline_id)
        store = await self.store()
        await store.delete_guideline(guideline_id)
        self.guidelines.delete(guideline_id)

    async def close(self) -> None:
        """Освободить векторное хранилище, треды и клиенты, если они открывались."""
        self._chat = None
        if self._thread_store is not None:
            await self._thread_store.close()
            self._thread_store = None
        if self._store is not None:
            try:
                await self._store.close()
            except VectorStoreError as exc:
                logger.warning("Failed to close vector store: %s", exc)
            self._store = None
        if self._embedder is not None:
            await self._embedder.aclose()
            self._embedder = None
        # Внешние клиенты живут столько же, сколько процесс: соединения переиспользуются
        self._llm = None
