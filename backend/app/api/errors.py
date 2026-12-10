from fastapi import Request
from fastapi.responses import JSONResponse

from app.domain.errors import AppError
from app.infrastructure.errors import EmbeddingError


async def app_error_handler(_: Request, exc: AppError) -> JSONResponse:
    """Смапить доменную ошибку в HTTP-ответ по её коду."""
    detail = exc.detail if exc.detail is not None else str(exc)
    if isinstance(exc, EmbeddingError):
        detail = f"сервис эмбеддингов недоступен: {exc}"
    return JSONResponse(status_code=exc.status_code, content={"detail": detail})
