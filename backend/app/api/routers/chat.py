"""Эндпоинты чата по выбранным клинрекам."""

import logging
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends

from app.api.dependencies import get_runtime
from app.application.chat import ChatService
from app.application.schemas.chat import ChatAnswer, ChatAskRequest, ChatThread
from app.runtime import Runtime

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/chat", tags=["chat"])


async def get_chat_service(runtime: Annotated[Runtime, Depends(get_runtime)]) -> ChatService:
    """Сервис чата поверх долгоживущих зависимостей рантайма."""
    return await runtime.chat_service()


@router.post(
    "/ask",
    response_model=ChatAnswer,
    summary="Ответить на вопрос по выбранным клинрекам",
    responses={
        400: {"description": "Пустой вопрос, нет документов или их слишком много"},
        404: {"description": "Клинрек или тред не найдены"},
        409: {"description": "Клинрек не готов отвечать на вопросы"},
        502: {"description": "Сервис эмбеддингов или LLM недоступен либо отказал"},
        503: {"description": "Векторное хранилище или хранилище тредов недоступно"},
    },
)
async def ask(
    service: Annotated[ChatService, Depends(get_chat_service)],
    request: ChatAskRequest,
) -> ChatAnswer:
    """Ответить по фрагментам выбранных клинреков в треде диалога."""
    return await service.ask(request)


@router.get(
    "/threads/{thread_id}",
    response_model=ChatThread,
    summary="Отдать ленту треда диалога",
    responses={404: {"description": "Тред не найден"}},
)
async def thread(
    service: Annotated[ChatService, Depends(get_chat_service)],
    thread_id: UUID,
) -> ChatThread:
    """Вернуть сохранённые ходы треда для восстановления разговора."""
    return await service.thread(thread_id)
