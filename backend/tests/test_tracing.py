"""Проверки настроек трейсинга и того, что уходит в его шаг поиска."""

import json
import os
from uuid import uuid4

import pytest

from app.application.retrieval import SearchResult
from app.config import TracingSettings
from app.domain.chunk import Chunk, ChunkRect
from app.infrastructure.tracing import retrieval_inputs, retrieval_outputs
from app.infrastructure.vector_store import ScoredChunk

CHUNK_TEXT = "Целевой уровень АД — ниже 140/90 мм рт. ст."


def _settings(**kwargs: object) -> TracingSettings:
    return TracingSettings(_env_file=None, **kwargs)


@pytest.fixture(autouse=True)
def clean_langsmith_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Трейсинг в тестах не должен включаться переменными машины разработчика."""
    for name in (
        "LANGSMITH_TRACING",
        "LANGSMITH_API_KEY",
        "LANGSMITH_PROJECT",
        "LANGSMITH_ENDPOINT",
    ):
        monkeypatch.delenv(name, raising=False)


def test_tracing_is_off_by_default() -> None:
    """Трейсинг выключен, пока его не включили явно."""
    settings = _settings()

    assert settings.active is False
    assert settings.apply() is False


def test_key_without_flag_does_not_enable(monkeypatch: pytest.MonkeyPatch) -> None:
    """Один ключ без флага ничего не включает."""
    monkeypatch.setenv("LANGSMITH_API_KEY", "secret-key")

    settings = _settings()

    assert settings.active is False
    assert settings.apply() is False
    assert "LANGSMITH_TRACING" not in _env()


def test_apply_moves_settings_to_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """Настройки из .env обязаны попасть в окружение: SDK читает его, а не модели."""
    monkeypatch.setenv("LANGSMITH_TRACING", "true")
    monkeypatch.setenv("LANGSMITH_API_KEY", "secret-key")
    monkeypatch.setenv("LANGSMITH_PROJECT", "smart-doctor-test")

    settings = _settings()

    assert settings.active is True
    assert settings.apply() is True
    assert _env()["LANGSMITH_TRACING"] == "true"
    assert _env()["LANGSMITH_API_KEY"] == "secret-key"
    assert _env()["LANGSMITH_PROJECT"] == "smart-doctor-test"


def test_retrieval_inputs_have_no_question_text() -> None:
    """Во вход шага поиска идёт длина тезиса, а не сам вопрос."""
    question = "секретный вопрос"
    processed = retrieval_inputs(
        {"self": object(), "expression": question, "guideline_ids": [uuid4()]}
    )

    assert processed["expression_chars"] == len(question)
    assert question not in repr(processed)
    assert len(processed["guideline_ids"]) == 1


def test_retrieval_outputs_have_no_chunk_text() -> None:
    """В выдачу шага поиска идут адреса и близость фрагментов, а не их текст."""
    chunk = Chunk(
        chunk_id=uuid4(),
        guideline_id=uuid4(),
        guideline_version=1,
        section="3.2. Целевые уровни",
        text=CHUNK_TEXT,
        chunk_index=0,
        page=9,
        bbox=(0.0, 0.0, 1.0, 1.0),
        rects=[ChunkRect(page=9, bbox=(0.0, 0.0, 1.0, 1.0))],
    )
    result = SearchResult(items=[ScoredChunk(chunk=chunk, score=0.8123)], found=3, kept=1)

    processed = retrieval_outputs(result)

    assert (processed["found"], processed["kept"]) == (3, 1)
    fragment = processed["fragments"][0]
    assert fragment["chunk_id"] == str(chunk.chunk_id)
    assert fragment["section"] == "3.2. Целевые уровни"
    assert (fragment["page"], fragment["chars"], fragment["score"]) == (9, len(CHUNK_TEXT), 0.8123)
    assert CHUNK_TEXT not in json.dumps(processed, ensure_ascii=False)


def _env() -> dict[str, str]:
    return {name: value for name, value in os.environ.items() if name.startswith("LANGSMITH_")}
