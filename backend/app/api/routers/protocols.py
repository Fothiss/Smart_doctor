"""Эндпоинты черновика врачебного протокола."""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.dependencies import get_runtime
from app.application.protocols import ProtocolService
from app.application.schemas.protocol import ProtocolDraftRequest, ProtocolDraftResponse
from app.runtime import Runtime

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/protocols", tags=["protocols"])


def get_protocol_service(runtime: Annotated[Runtime, Depends(get_runtime)]) -> ProtocolService:
    """Сервис протоколов: работает поверх сервиса клинреков из рантайма."""
    return ProtocolService(runtime.guidelines)


@router.post(
    "/validate",
    response_model=ProtocolDraftResponse,
    summary="Проверить черновик протокола",
    responses={
        400: {"description": "Форма не прошла проверку; в причине названо поле"},
        404: {"description": "Клинрек или указанная версия не найдены"},
        409: {"description": "Клинрек не готов к проверке"},
    },
)
def validate_protocol(
    service: Annotated[ProtocolService, Depends(get_protocol_service)],
    draft: ProtocolDraftRequest,
) -> ProtocolDraftResponse:
    """Проверить форму, подтвердить клинрек и вернуть атомарные пункты."""
    return service.validate(draft)
