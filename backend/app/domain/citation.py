from uuid import UUID

from pydantic import BaseModel, Field


class Citation(BaseModel):
    """Подтверждённая ссылка на фрагмент клинрека."""

    n: int = Field(ge=1, description="Номер фрагмента, на который ссылается ответ")
    chunk_id: UUID
    guideline_id: UUID
    guideline_version: int = Field(ge=1, description="Версия документа на момент индексации")
    guideline_title: str
    section: str | None = Field(default=None, description="Заголовок раздела клинрека")
    page: int = Field(ge=1, description="Страница первого прямоугольника фрагмента")
    quote: str = Field(min_length=1, description="Дословная цитата из фрагмента")
