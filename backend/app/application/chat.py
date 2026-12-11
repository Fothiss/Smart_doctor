"""Чат по выбранным клинрекам: ход диалога в треде и ответ по фрагментам."""

import logging
from uuid import UUID, uuid4

from langgraph.graph.state import CompiledStateGraph

from app.application.schemas.chat import ChatAnswer, ChatAskRequest, ChatThread, ChatTurn
from app.domain.errors import ChatThreadNotFoundError

logger = logging.getLogger(__name__)


class ChatService:
    """Вопрос врача к выбранным клинрекам и лента треда."""

    def __init__(self, graph: CompiledStateGraph) -> None:
        self._graph = graph

    async def ask(self, request: ChatAskRequest) -> ChatAnswer:
        """Ответить на вопрос в треде; новый тред создаётся, если идентификатора нет."""
        thread_id = request.thread_id or uuid4()
        if request.thread_id is not None and not await self._exists(thread_id):
            raise ChatThreadNotFoundError(thread_id)
        state = await self._graph.ainvoke(
            {
                "thread_id": str(thread_id),
                "question": request.question,
                "guideline_ids": [str(item) for item in request.guideline_ids],
            },
            _config(thread_id),
        )
        return ChatAnswer.model_validate(state["reply"])

    async def thread(self, thread_id: UUID) -> ChatThread:
        """Отдать ленту треда: интерфейс восстанавливает разговор после перезагрузки."""
        if not await self._exists(thread_id):
            raise ChatThreadNotFoundError(thread_id)
        snapshot = await self._graph.aget_state(_config(thread_id))
        turns = [
            ChatTurn.model_validate(item) for item in (snapshot.values.get("turns") or [])
        ]
        return ChatThread(thread_id=thread_id, turns=turns)

    async def _exists(self, thread_id: UUID) -> bool:
        """Начат ли тред: состояние появляется, как только граф записал первый ход."""
        snapshot = await self._graph.aget_state(_config(thread_id))
        return bool(snapshot.values.get("thread_id"))


def _config(thread_id: UUID) -> dict[str, dict[str, str]]:
    """Конфигурация запуска: состояние привязано к треду."""
    return {"configurable": {"thread_id": str(thread_id)}}
