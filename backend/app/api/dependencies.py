"""Провайдеры зависимостей API-слоя."""

from typing import Annotated

from fastapi import Depends, Request

from app.application.guidelines import GuidelineService
from app.runtime import Runtime

RUNTIME_STATE_ATTR = "runtime"


def get_runtime(request: Request) -> Runtime:
    """Достать собранные зависимости приложения из состояния FastAPI."""
    runtime = getattr(request.app.state, RUNTIME_STATE_ATTR, None)
    if runtime is None:
        raise RuntimeError("application runtime is not initialised")
    return runtime


def get_guideline_service(
    runtime: Annotated[Runtime, Depends(get_runtime)],
) -> GuidelineService:
    """Сервис клинреков — провайдер зависимостей API-слоя."""
    return runtime.guidelines
