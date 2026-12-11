"""Схемы чата по клинрекам."""

from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.domain.citation import Citation


class ChatMessage(BaseModel):
    """Сообщение диалога: вопрос врача или текст ответа."""

    role: Literal["user", "assistant"] = Field(description="Кто написал сообщение")
    text: str = Field(description="Текст сообщения")


class ChatAskRequest(BaseModel):
    """Вопрос врача по выбранным клинрекам."""

    guideline_ids: list[UUID] = Field(
        default_factory=list, description="Клинреки, по которым разрешено искать"
    )
    question: str = Field(default="", description="Вопрос целиком, без опоры на историю")
    thread_id: UUID | None = Field(
        default=None,
        description="Тред диалога; пусто — сервер начинает новый и возвращает его идентификатор",
    )


class ChatStatus(StrEnum):
    """Чем закончился вопрос."""

    ANSWERED = "answered"
    NOT_FOUND = "not_found"


class SearchInfo(BaseModel):
    """Какой запрос ушёл в поиск и что с ним сделало переписывание."""

    expression: str = Field(description="Текст поискового запроса")
    rewritten: bool = Field(description="False — использована склейка с прошлым вопросом")
    constraints_lost: int = Field(
        ge=0, description="Сколько условий вопроса не попало в переписанный запрос"
    )


class ChatGuidelineRef(BaseModel):
    """Документ, по которому шёл поиск."""

    guideline_id: UUID
    title: str
    version: int = Field(ge=1)


class ChatAnswer(BaseModel):
    """Ответ чата: либо текст со ссылками, либо отказ «не найдено»."""

    status: ChatStatus
    answer: str | None = Field(default=None, description="Текст ответа с маркерами [n]")
    citations: list[Citation] = Field(
        default_factory=list, description="Только подтверждённые ссылки"
    )
    search: SearchInfo
    searched_guidelines: list[ChatGuidelineRef] = Field(default_factory=list)
    thread_id: UUID = Field(description="Тред, к которому относится ответ")


class ChatTurn(BaseModel):
    """Один ход треда: вопрос врача и ответ на него."""

    question: str
    answer: ChatAnswer


class ChatThread(BaseModel):
    """Лента треда: ходы в порядке добавления."""

    thread_id: UUID
    turns: list[ChatTurn] = Field(default_factory=list)
