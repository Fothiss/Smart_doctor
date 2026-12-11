"""Проверки рантайма: ленивые клиенты, треды и безопасное закрытие."""

import pytest
from fakes import FakeThreadStore

from app.config import Settings
from app.domain.errors import ChatThreadStoreError
from app.infrastructure.llm import GigaChatClient
from app.runtime import Runtime


def test_llm_is_created_lazily(settings: Settings) -> None:
    """Клиент LLM не создаётся, пока его не спросили: экраны работают без ключа."""
    runtime = Runtime(settings)

    assert runtime._llm is None
    client = runtime.llm
    assert isinstance(client, GigaChatClient)
    assert runtime._llm is client


async def test_close_without_dependencies_does_not_fail(settings: Settings) -> None:
    """Закрытие рантайма без открытых хранилища и клиента не поднимает ошибок."""
    runtime = Runtime(settings)

    await runtime.close()

    assert runtime._llm is None
    assert runtime._store is None


async def test_close_releases_llm(settings: Settings) -> None:
    """После закрытия клиент LLM отпускается: он не переживает lifespan приложения."""
    runtime = Runtime(settings)
    client = runtime.llm

    await runtime.close()

    assert client is not None
    assert runtime._llm is None


async def test_thread_store_without_dsn_is_an_error(settings: Settings) -> None:
    """Без DATABASE_URL треды недоступны, и это явная ошибка домена, а не падение."""
    runtime = Runtime(settings)

    with pytest.raises(ChatThreadStoreError, match="DATABASE_URL is not set"):
        await runtime.thread_store()


async def test_given_thread_store_is_used_and_closed(settings: Settings) -> None:
    """Подменённое хранилище тредов не открывается заново и закрывается на остановке."""
    store = FakeThreadStore()
    runtime = Runtime(settings, thread_store=store)  # type: ignore[arg-type]

    assert await runtime.thread_store() is store

    await runtime.close()

    assert store.closed is True
    assert runtime._thread_store is None
