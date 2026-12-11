"""Сборка FastAPI-приложения."""

import asyncio
import logging
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI

from app.api.errors import app_error_handler
from app.api.routers import chat, chunks, guidelines, health, protocols
from app.config import Settings, get_settings
from app.domain.errors import AppError
from app.runtime import Runtime

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None, runtime: Runtime | None = None) -> FastAPI:
    """Собрать приложение со всеми роутерами."""
    settings = settings if settings is not None else get_settings()
    settings.tracing.apply()
    resolved = runtime if runtime is not None else Runtime(settings)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        """Снять зависшие индексации на старте и закрыть хранилище на выходе."""
        resolved.start()
        try:
            yield
        finally:
            await resolved.close()

    app = FastAPI(
        title=settings.backend.app_name,
        version=settings.backend.app_version,
        lifespan=lifespan,
    )
    app.state.runtime = resolved
    app.add_exception_handler(AppError, app_error_handler)
    app.include_router(health.router)
    app.include_router(guidelines.router)
    app.include_router(chunks.router)
    app.include_router(protocols.router)
    app.include_router(chat.router)
    return app


def main() -> None:
    """Поднять сервер с настройками из окружения."""
    settings = get_settings()
    logging.basicConfig(
        level=settings.backend.log_level.upper(),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    app = create_app(settings)
    host = settings.backend.host
    port = settings.backend.port
    log_level = settings.backend.log_level.lower()
    if sys.platform == "win32":
        # Асинхронный psycopg не работает в ProactorEventLoop, а uvicorn на Windows
        # запускается именно в нём: цикл задаётся явно, иначе треды не открываются
        server = uvicorn.Server(uvicorn.Config(app, host=host, port=port, log_level=log_level))
        asyncio.run(server.serve(), loop_factory=asyncio.SelectorEventLoop)
        return
    uvicorn.run(app, host=host, port=port, log_level=log_level)
