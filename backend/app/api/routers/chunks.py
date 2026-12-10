"""Эндпоинты фрагментов клинрека."""

import logging
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Path, status

from app.api.dependencies import get_runtime
from app.domain.chunk import Chunk
from app.runtime import Runtime

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/chunks", tags=["chunks"])


@router.get(
    "/{chunk_id}",
    response_model=Chunk,
    summary="Фрагмент клинрека по идентификатору",
    responses={
        404: {"description": "Фрагмент не найден"},
        503: {"description": "Векторное хранилище недоступно"},
    },
)
async def get_chunk(
    runtime: Annotated[Runtime, Depends(get_runtime)],
    chunk_id: Annotated[UUID, Path(description="Идентификатор фрагмента из вердикта")],
) -> Chunk:
    """Вернуть текст цитаты и прямоугольники её подсветки в оригинале."""
    store = await runtime.store()
    chunk = await store.get(chunk_id)
    if chunk is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=f"chunk {chunk_id} not found"
        )
    return chunk
