"""Эндпоинты чата по выбранным клинрекам."""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.dependencies import get_runtime
from app.application.chat import ChatService
from app.application.query_rewrite import QueryRewriter
from app.application.retrieval import RetrievalService
from app.application.schemas.chat import ChatAnswer, ChatAskRequest
from app.runtime import Runtime

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/chat", tags=["chat"])


async def get_chat_service(runtime: Annotated[Runtime, Depends(get_runtime)]) -> ChatService:
    """Собрать сервис чата поверх долгоживущих зависимостей рантайма."""
    chat = runtime.settings.chat
    store = await runtime.store()
    return ChatService(
        guidelines=runtime.guidelines,
        retrieval=RetrievalService(
            runtime.embedder,
            store,
            top_k=chat.top_k,
            max_context_chars=chat.max_context_chars,
            min_score=chat.min_score,
        ),
        rewriter=QueryRewriter(runtime.llm, window=chat.history_window),
        llm=runtime.llm,
        settings=chat,
    )


@router.post(
    "/ask",
    response_model=ChatAnswer,
    summary="Ответить на вопрос по выбранным клинрекам",
    responses={
        400: {"description": "Пустой вопрос, нет документов или их слишком много"},
        404: {"description": "Клинрек не найден"},
        409: {"description": "Клинрек не готов отвечать на вопросы"},
        502: {"description": "Сервис эмбеддингов или LLM недоступен либо отказал"},
        503: {"description": "Векторное хранилище недоступно"},
    },
)
async def ask(
    service: Annotated[ChatService, Depends(get_chat_service)],
    request: ChatAskRequest,
) -> ChatAnswer:
    """Ответить по фрагментам выбранных клинреков."""
    return await service.ask(request)
