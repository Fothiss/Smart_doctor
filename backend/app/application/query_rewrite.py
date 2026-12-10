"""Переписывание вопроса врача в поисковый тезис."""

import logging
from collections.abc import Sequence
from dataclasses import dataclass

from app.application.prompts.rewrite import (
    REWRITE_SYSTEM,
    DialogueMessage,
    SearchQuery,
    render_human,
)
from app.domain.ports import LLMClient, ModelRole

logger = logging.getLogger(__name__)
MIN_EXPRESSION_CHARS = 15
MAX_EXPRESSION_CHARS = 400


@dataclass(frozen=True)
class RewrittenQuery:
    """Поисковый тезис вместе с признаками того, откуда он взялся."""

    expression: str
    rewritten: bool

    constraints_lost: int

    is_followup: bool


def normalize(text: str) -> str:
    """Привести текст к виду, пригодному для сравнения: регистр, ё, пробелы."""
    lowered = text.lower().replace("ё", "е")
    return " ".join(lowered.split())


class QueryRewriter:
    """Превращает вопрос и окно истории в тезис для векторного поиска."""

    def __init__(self, llm: LLMClient, window: int) -> None:
        self._llm = llm
        self._window = window

    async def rewrite(self, question: str, history: Sequence[DialogueMessage]) -> RewrittenQuery:
        """Сформировать поисковый тезис под текущий вопрос."""
        window = list(history)[-self._window :] if self._window > 0 else []
        parsed = await self._llm.structured(
            REWRITE_SYSTEM,
            render_human(question, window),
            SearchQuery,
            role=ModelRole.REWRITE,
        )
        return accept(parsed, question, window)


def accept(parsed: SearchQuery, question: str, window: Sequence[DialogueMessage]) -> RewrittenQuery:
    """Принять тезис модели или откатиться на склейку."""
    expression = " ".join(parsed.expression.split())
    if len(expression) < MIN_EXPRESSION_CHARS:
        logger.info("Rewrite returned a too short expression")
        return _fallback(question, window, constraints_lost=0, is_followup=parsed.is_followup)

    lost = [item for item in parsed.constraints if not _contains(expression, item)]
    if lost:
        logger.info("Rewrite dropped %d constraints", len(lost))
        return _fallback(
            question, window, constraints_lost=len(lost), is_followup=parsed.is_followup
        )

    return RewrittenQuery(
        expression=expression[:MAX_EXPRESSION_CHARS],
        rewritten=True,
        constraints_lost=0,
        is_followup=parsed.is_followup,
    )


def _contains(expression: str, constraint: str) -> bool:
    """Входит ли условие в тезис с точностью до регистра и пробелов."""
    needle = normalize(constraint)
    return needle == "" or needle in normalize(expression)


def _fallback(
    question: str,
    window: Sequence[DialogueMessage],
    *,
    constraints_lost: int,
    is_followup: bool,
) -> RewrittenQuery:
    """Детерминированная склейка: предмет разговора сохраняется без модели."""
    previous = next(
        (message.text for message in reversed(list(window)) if message.role == "user"), None
    )
    expression = question if previous is None else f"{previous} {question}"
    return RewrittenQuery(
        expression=expression[:MAX_EXPRESSION_CHARS],
        rewritten=False,
        constraints_lost=constraints_lost,
        is_followup=is_followup if previous is not None else False,
    )
