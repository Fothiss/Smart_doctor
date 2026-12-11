"""Граф чата по клинрекам: ход диалога в чекпоинтере, поиск и ответ с цитатами."""

import logging
from collections.abc import Sequence
from typing import Any, TypedDict
from uuid import UUID

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from app.application.guidelines import GuidelineService
from app.application.prompts.chat import CHAT_SYSTEM, render_human
from app.application.query_rewrite import QueryRewriter
from app.application.retrieval import Searcher, SearchResult
from app.application.schemas.chat import (
    ChatAnswer,
    ChatGuidelineRef,
    ChatMessage,
    ChatStatus,
    SearchInfo,
)
from app.config.chat import ChatSettings
from app.domain.chat import ContextFragment, LlmAnswer
from app.domain.chunk import Chunk
from app.domain.citations import drop_unsupported_markers, resolve_citations
from app.domain.errors import (
    ChatGuidelineNotFoundError,
    ChatGuidelineNotReadyError,
    ChatRequestError,
    GuidelineNotFoundError,
)
from app.domain.guideline import Guideline, GuidelineStatus
from app.domain.ports import LLMClient, ModelRole

logger = logging.getLogger(__name__)
QUESTION_MAX_CHARS = 2000


class ChatState(TypedDict, total=False):
    """Состояние треда: ходы копятся в чекпоинтере, остальные поля — текущий ход."""

    thread_id: str
    question: str
    guideline_ids: list[str]
    turns: list[dict[str, Any]]
    searched: list[dict[str, Any]]
    expression: str
    rewritten: bool
    constraints_lost: int
    fragments: list[dict[str, Any]]
    reply: dict[str, Any]


class ChatGraph:
    """Узлы хода диалога поверх существующих сервисов."""

    def __init__(
        self,
        guidelines: GuidelineService,
        rewriter: QueryRewriter,
        retrieval: Searcher,
        llm: LLMClient,
        settings: ChatSettings,
    ) -> None:
        self._guidelines = guidelines
        self._rewriter = rewriter
        self._retrieval = retrieval
        self._llm = llm
        self._settings = settings

    def compile(self, checkpointer: BaseCheckpointSaver | None) -> CompiledStateGraph:
        """Собрать граф: состояние треда хранит переданный чекпоинтер."""
        graph = StateGraph(ChatState)
        graph.add_node("validate", self._validate)
        graph.add_node("rewrite", self._rewrite)
        graph.add_node("retrieve", self._retrieve)
        graph.add_node("answer", self._answer)
        graph.add_edge(START, "validate")
        graph.add_edge("validate", "rewrite")
        graph.add_edge("rewrite", "retrieve")
        graph.add_edge("retrieve", "answer")
        graph.add_edge("answer", END)
        return graph.compile(checkpointer=checkpointer)

    async def _validate(self, state: ChatState) -> dict[str, Any]:
        """Проверить вопрос и выбранные документы, свести их к сведениям для ответа."""
        question = _require_question(state.get("question", ""))
        guidelines = self._resolve_guidelines(state.get("guideline_ids") or [])
        return {
            "thread_id": state.get("thread_id", ""),
            "question": question,
            "guideline_ids": [str(item.guideline_id) for item in guidelines],
            "searched": [
                ChatGuidelineRef(
                    guideline_id=item.guideline_id,
                    title=item.title,
                    version=item.version,
                ).model_dump(mode="json")
                for item in guidelines
            ],
        }

    async def _rewrite(self, state: ChatState) -> dict[str, Any]:
        """Построить поисковый тезис по вопросу и окну треда."""
        window = _window(state.get("turns") or [], self._settings.history_window)
        rewritten = await self._rewriter.rewrite(state["question"], window)
        return {
            "expression": rewritten.expression,
            "rewritten": rewritten.rewritten,
            "constraints_lost": rewritten.constraints_lost,
        }

    async def _retrieve(self, state: ChatState) -> dict[str, Any]:
        """Найти фрагменты и записать событие поиска без текста документа."""
        found = await self._retrieval.search(
            state["expression"], [UUID(item) for item in state["guideline_ids"]]
        )
        _log_retrieval(
            state["question"], state["rewritten"], state["constraints_lost"], found
        )
        return {
            "fragments": [
                {"chunk": item.chunk.model_dump(mode="json"), "score": item.score}
                for item in found.items
            ]
        }

    async def _answer(self, state: ChatState) -> dict[str, Any]:
        """Ответить по найденным фрагментам и сохранить ход в треде."""
        fragments = _context_fragments(state)
        search = SearchInfo(
            expression=state["expression"],
            rewritten=state["rewritten"],
            constraints_lost=state["constraints_lost"],
        )
        searched = [ChatGuidelineRef.model_validate(item) for item in state["searched"]]
        reply = await self._reply(
            state["question"], fragments, search, searched, state["thread_id"]
        )
        turn = {"question": state["question"], "answer": reply.model_dump(mode="json")}
        turns = [*(state.get("turns") or []), turn]
        return {"reply": reply.model_dump(mode="json"), "turns": turns}

    async def _reply(
        self,
        question: str,
        fragments: list[ContextFragment],
        search: SearchInfo,
        searched: Sequence[ChatGuidelineRef],
        thread_id: str,
    ) -> ChatAnswer:
        """Ответ модели с проверкой ссылок либо отказ по существу вопроса."""
        if not fragments:
            return _not_found(search, searched, thread_id)
        parsed: LlmAnswer = await self._llm.structured(
            CHAT_SYSTEM, render_human(question, fragments), LlmAnswer, role=ModelRole.ANSWER
        )
        citations = resolve_citations(parsed, fragments)
        if not citations:
            logger.info("Chat answer rejected: no confirmed citations")
            return _not_found(search, searched, thread_id)
        answer = drop_unsupported_markers(parsed.answer, {citation.n for citation in citations})
        if answer == "":
            logger.info("Chat answer rejected: empty text after marker cleanup")
            return _not_found(search, searched, thread_id)
        return ChatAnswer(
            status=ChatStatus.ANSWERED,
            answer=answer,
            citations=citations,
            search=search,
            searched_guidelines=list(searched),
            thread_id=UUID(thread_id),
        )

    def _resolve_guidelines(self, raw_ids: Sequence[str]) -> list[Guideline]:
        """Проверить выбранные документы и вернуть их метаданные."""
        ids = list(dict.fromkeys(raw_ids))
        if not ids:
            raise ChatRequestError("at least one guideline is required")
        if len(ids) > self._settings.max_guidelines:
            raise ChatRequestError(
                f"more than {self._settings.max_guidelines} guidelines are not supported"
            )

        resolved: list[Guideline] = []
        for raw in ids:
            guideline_id = UUID(raw)
            try:
                guideline = self._guidelines.get(guideline_id)
            except GuidelineNotFoundError as exc:
                raise ChatGuidelineNotFoundError(guideline_id) from exc
            if guideline.status is not GuidelineStatus.READY:
                raise ChatGuidelineNotReadyError(guideline)
            resolved.append(guideline)
        return resolved


def _require_question(raw: str) -> str:
    """Потребовать непустой вопрос в пределах длины."""
    question = (raw or "").strip()
    if not question:
        raise ChatRequestError("question is required")
    if len(question) > QUESTION_MAX_CHARS:
        raise ChatRequestError(f"question is longer than {QUESTION_MAX_CHARS} characters")
    return question


def _window(turns: Sequence[dict[str, Any]], limit: int) -> list[ChatMessage]:
    """Собрать окно треда: вопрос и текст ответа на каждый ход, последние сообщения."""
    messages: list[ChatMessage] = []
    for turn in turns:
        messages.append(ChatMessage(role="user", text=turn["question"]))
        text = (turn.get("answer") or {}).get("answer")
        if text:
            messages.append(ChatMessage(role="assistant", text=text))
    return messages[-limit:] if limit > 0 else []


def _context_fragments(state: ChatState) -> list[ContextFragment]:
    """Восстановить фрагменты контекста из состояния треда."""
    titles = {UUID(item["guideline_id"]): item["title"] for item in state["searched"]}
    fragments: list[ContextFragment] = []
    for index, item in enumerate(state.get("fragments") or []):
        chunk = Chunk.model_validate(item["chunk"])
        fragments.append(
            ContextFragment(
                n=index + 1,
                chunk=chunk,
                guideline_title=titles[chunk.guideline_id],
            )
        )
    return fragments


def _log_retrieval(
    question: str, rewritten: bool, constraints_lost: int, result: SearchResult
) -> None:
    """Записать событие поиска: адреса и близость фрагментов, без их текста."""
    fragments = ", ".join(
        f"{item.chunk.chunk_id}:{item.score:.4f}:{len(item.chunk.text)}" for item in result.items
    )
    logger.info(
        "Chat retrieval: question_chars=%d rewritten=%s constraints_lost=%d "
        "found=%d kept=%d fragments=%s",
        len(question),
        rewritten,
        constraints_lost,
        result.found,
        result.kept,
        fragments,
    )


def _not_found(
    search: SearchInfo,
    searched: Sequence[ChatGuidelineRef],
    thread_id: str,
) -> ChatAnswer:
    """Отказ по существу вопроса: ответа в документах нет."""
    return ChatAnswer(
        status=ChatStatus.NOT_FOUND,
        answer=None,
        citations=[],
        search=search,
        searched_guidelines=list(searched),
        thread_id=UUID(thread_id),
    )
