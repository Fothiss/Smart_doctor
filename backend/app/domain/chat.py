from dataclasses import dataclass

from pydantic import BaseModel, Field

from app.domain.chunk import Chunk


class LlmCitation(BaseModel):
    """Ссылка модели на фрагмент контекста."""

    n: int = Field(ge=1, description="Номер фрагмента из контекста, от 1 до числа фрагментов")
    quote: str = Field(
        min_length=1, description="Дословная фраза из этого фрагмента, без пересказа"
    )


class LlmAnswer(BaseModel):
    """Ответ модели: текст с маркерами [n] и список использованных фрагментов."""

    answer: str = Field(description="Ответ по-русски с маркерами [n] после каждого факта")
    citations: list[LlmCitation] = Field(
        description="Фрагменты, на которых построен ответ; пустой список — ответа нет"
    )


@dataclass(frozen=True)
class ContextFragment:
    """Фрагмент контекста с номером, на который ссылается модель."""

    n: int
    chunk: Chunk
    guideline_title: str
