from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

if TYPE_CHECKING:
    from app.domain.guideline import Guideline


class AppError(Exception):
    """Базовая ошибка приложения с кодом ответа по умолчанию."""

    status_code: int = 500
    detail: object | None = None


class DomainError(AppError):
    """Нарушено доменное правило или инвариант."""


class GuidelineError(AppError):
    """Базовая ошибка приёма клинрека."""


class InvalidGuidelineError(GuidelineError):
    """Файл отсутствует или не является PDF."""

    status_code = 400


class GuidelineTooLargeError(GuidelineError):
    """Файл превышает допустимый размер."""

    status_code = 413


class DuplicateGuidelineError(GuidelineError):
    """PDF с таким же содержимым уже загружен."""

    status_code = 409

    def __init__(self, guideline: Guideline) -> None:
        super().__init__(f"guideline {guideline.guideline_id} has the same sha256")
        self.guideline = guideline
        self.detail = {
            "message": "guideline with the same content already exists",
            "guideline_id": str(guideline.guideline_id),
        }


class GuidelineNotFoundError(GuidelineError):
    """Клинрек или запрошенная версия документа не найдены."""

    status_code = 404

    def __init__(self, guideline_id: UUID, version: int | None = None) -> None:
        message = f"guideline {guideline_id} not found"
        if version is not None:
            message = f"guideline {guideline_id} version {version} not found"
        super().__init__(message)
        self.guideline_id = guideline_id
        self.version = version


class ChatError(AppError):
    """Базовая ошибка чата."""


class ChatRequestError(ChatError):
    """Запрос непригоден: пустой вопрос, нет документов, слишком много документов."""

    status_code = 400


class ChatGuidelineNotFoundError(ChatError):
    """Выбранного клинрека нет в библиотеке."""

    status_code = 404

    def __init__(self, guideline_id: UUID) -> None:
        super().__init__(f"guideline {guideline_id} not found")
        self.guideline_id = guideline_id


class ChatGuidelineNotReadyError(ChatError):
    """Клинрек ещё не готов: его фрагментов не существует."""

    status_code = 409

    def __init__(self, guideline: Guideline) -> None:
        super().__init__(
            f"guideline {guideline.guideline_id} is {guideline.status.value}, "
            "only ready guidelines can answer questions"
        )
        self.guideline = guideline


class ChatThreadNotFoundError(ChatError):
    """Треда диалога нет: его нужно начинать заново, а не продолжать."""

    status_code = 404

    def __init__(self, thread_id: UUID) -> None:
        super().__init__(f"chat thread {thread_id} not found")
        self.thread_id = thread_id


class ChatThreadStoreError(ChatError):
    """Хранилище тредов недоступно: без него диалог не продолжить."""

    status_code = 503

    def __init__(self, reason: str) -> None:
        super().__init__(f"thread store is unavailable: {reason}")


class ProtocolError(AppError):
    """Базовая ошибка работы с черновиком протокола."""


class ProtocolFormError(ProtocolError):
    """Форма не прошла проверку: поле названо, чтобы интерфейс мог его подсветить."""

    status_code = 400

    def __init__(self, field: str, message: str) -> None:
        super().__init__(f"{field}: {message}")
        self.field = field
        self.reason = message


class GuidelineNotReadyError(ProtocolError):
    """Выбранный клинрек ещё не готов к проверке."""

    status_code = 409

    def __init__(self, guideline: Guideline) -> None:
        super().__init__(
            f"guideline {guideline.guideline_id} is {guideline.status.value}, "
            "only ready guidelines can be used"
        )
        self.guideline = guideline


class IndexingError(AppError):
    """Базовая ошибка индексации."""


class IndexingInProgressError(IndexingError):
    """Индексация этого клинрека уже идёт."""

    status_code = 409

    def __init__(self, guideline_id: UUID) -> None:
        super().__init__(f"indexing is already running for guideline {guideline_id}")
        self.guideline_id = guideline_id


class IndexingFailedError(IndexingError):
    """Индексация невозможна: документ непригоден."""


class InvalidIcdCodeError(DomainError, ValueError):
    """Код не соответствует формату МКБ-10."""

    status_code = 422

    def __init__(self, code: str) -> None:
        super().__init__(f"invalid ICD code: {code!r}")
        self.code = code


class PdfTextError(AppError):
    """PDF не удалось прочитать."""


class MissingTextLayerError(PdfTextError):
    """В PDF нет текстового слоя: нужен OCR, чанкинг по пустому тексту невозможен."""
