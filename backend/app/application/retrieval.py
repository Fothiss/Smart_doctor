"""Поиск фрагментов клинреков под вопрос чата."""

import logging
from collections.abc import Sequence
from uuid import UUID

from app.domain.ports import Embedder, ScoredChunk, VectorStore

logger = logging.getLogger(__name__)


class RetrievalService:
    """Векторный поиск с жёстким фильтром по выбранным клинрекам."""

    def __init__(
        self,
        embedder: Embedder,
        store: VectorStore,
        top_k: int = 8,
        max_context_chars: int = 12000,
        min_score: float = 0.0,
    ) -> None:
        self._embedder = embedder
        self._store = store
        self._top_k = top_k
        self._max_context_chars = max_context_chars
        self._min_score = min_score

    async def search(self, query: str, guideline_ids: Sequence[UUID]) -> list[ScoredChunk]:
        """Найти фрагменты под запрос."""
        if not guideline_ids:
            return []
        vector = await self._embedder.encode_query(query)
        found = await self._store.search(vector, list(guideline_ids), self._top_k)
        if self._min_score > 0:
            found = [item for item in found if item.score >= self._min_score]
        return fit_budget(found, self._max_context_chars)


def fit_budget(items: Sequence[ScoredChunk], max_chars: int) -> list[ScoredChunk]:
    """Уложить фрагменты в бюджет контекста, отбрасывая самые слабые."""
    selected: list[ScoredChunk] = []
    total = 0
    for item in items:
        length = len(item.chunk.text)
        if selected and total + length > max_chars:
            break
        selected.append(item)
        total += length
    if len(selected) < len(items):
        logger.info("Context budget dropped %d fragments", len(items) - len(selected))
    return selected
