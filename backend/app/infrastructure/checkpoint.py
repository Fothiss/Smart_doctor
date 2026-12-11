"""Чекпоинтер тредов чата на PostgreSQL."""

import logging

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

from app.config.database import DatabaseNotConfiguredError, DatabaseSettings
from app.domain.errors import ChatThreadStoreError

logger = logging.getLogger(__name__)
POOL_TIMEOUT_SECONDS = 10
"""Сколько ждать соединения с базой: запрос не должен висеть дольше."""


class PostgresThreadStore:
    """Чекпоинтер тредов: пул соединений и таблицы, которые создаёт LangGraph."""

    def __init__(self, saver: AsyncPostgresSaver, pool: AsyncConnectionPool) -> None:
        self._saver = saver
        self._pool = pool

    @property
    def saver(self) -> BaseCheckpointSaver:
        """Чекпоинтер, с которым компилируется граф чата."""
        return self._saver

    async def setup(self) -> None:
        """Создать таблицы чекпоинтера, если их ещё нет."""
        try:
            await self._saver.setup()
        except Exception as exc:
            raise ChatThreadStoreError(f"failed to prepare checkpoint tables: {exc}") from exc

    async def close(self) -> None:
        """Освободить пул соединений: сбой закрытия не должен срывать остановку."""
        try:
            await self._pool.close()
        except Exception as exc:
            logger.warning("Failed to close thread store: %s", exc)


async def build_thread_store(settings: DatabaseSettings) -> PostgresThreadStore:
    """Открыть пул соединений и подготовить чекпоинтер по DSN из настроек."""
    try:
        url = settings.psycopg_url
    except DatabaseNotConfiguredError as exc:
        raise ChatThreadStoreError("DATABASE_URL is not set") from exc

    pool = AsyncConnectionPool(
        conninfo=url,
        open=False,
        timeout=POOL_TIMEOUT_SECONDS,
        kwargs={"autocommit": True, "row_factory": dict_row, "connect_timeout": 5},
    )
    try:
        await pool.open()
        store = PostgresThreadStore(AsyncPostgresSaver(pool), pool)
        await store.setup()
    except ChatThreadStoreError:
        await pool.close()
        raise
    except Exception as exc:
        await pool.close()
        raise ChatThreadStoreError(f"cannot open thread store: {exc}") from exc
    logger.info("Thread store is ready")
    return store
