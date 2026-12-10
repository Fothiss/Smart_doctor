"""Схемы чата по клинрекам."""

from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.domain.citation import Citation


class ChunkRef(BaseModel):
    """Ссылка на фрагмент в предыдущем ответе ассистента."""

    chunk_id: UUID


class ChatMessage(BaseModel):
    """Сообщение ленты, которое присылает интерфейс."""

    role: Literal["user", "assistant"] = Field(description="Кто написал сообщение")
    text: str = Field(description="Текст сообщения")
    citations: list[ChunkRef] = Field(
        default_factory=list, description="Ссылки предыдущего ответа; сервером не используются"
    )


class ChatAskRequest(BaseModel):
    """Вопрос врача по выбранным клинрекам."""

    guideline_ids: list[UUID] = Field(
        default_factory=list, description="Клинреки, по которым разрешено искать"
    )
    question: str = Field(default="", description="Вопрос целиком, без опоры на историю")
    history: list[ChatMessage] = Field(
        default_factory=list, description="Лента диалога: влияет только на поисковый запрос"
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
