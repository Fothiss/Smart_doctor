"""Шаг трейсинга вокруг поиска: в трейс идут адреса и близость фрагментов, не текст."""

from collections.abc import Sequence
from typing import Any
from uuid import UUID

from langsmith import traceable

from app.application.retrieval import RetrievalService, SearchResult


def retrieval_inputs(inputs: dict[str, Any]) -> dict[str, Any]:
    """Что видно о входе поиска: длина тезиса и выбранные документы."""
    return {
        "expression_chars": len(inputs.get("expression", "")),
        "guideline_ids": [str(item) for item in inputs.get("guideline_ids") or ()],
    }


def retrieval_outputs(result: SearchResult) -> dict[str, Any]:
    """Что видно о выдаче: адреса, близость и размеры фрагментов без их текста."""
    return {
        "found": result.found,
        "kept": result.kept,
        "fragments": [
            {
                "chunk_id": str(item.chunk.chunk_id),
                "guideline_id": str(item.chunk.guideline_id),
                "score": round(item.score, 4),
                "section": item.chunk.section,
                "page": item.chunk.page,
                "chars": len(item.chunk.text),
            }
            for item in result.items
        ],
    }


class TracedRetrieval:
    """Поиск под отдельным шагом трейса."""

    def __init__(self, inner: RetrievalService) -> None:
        self._inner = inner

    @traceable(
        name="retrieval",
        run_type="retriever",
        process_inputs=retrieval_inputs,
        process_outputs=retrieval_outputs,
    )
    async def search(self, expression: str, guideline_ids: Sequence[UUID]) -> SearchResult:
        """Найти фрагменты и отдать выдачу со счётчиками."""
        return await self._inner.search(expression, guideline_ids)
