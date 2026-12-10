from app.domain.errors import AppError


class EmbeddingError(AppError):
    """Сервис эмбеддингов недоступен, отказал или вернул непригодный ответ."""

    status_code = 502


class EmbeddingAuthError(EmbeddingError):
    """Ключ авторизации отклонён или у него нет доступа к модели."""


class LLMError(AppError):
    """Модель недоступна, отказала или вернула ответ не по схеме."""

    status_code = 502


class LLMAuthError(LLMError):
    """Ключ авторизации отклонён провайдером."""


class VectorStoreError(AppError):
    """Хранилище недоступно или настроено несогласованно."""

    status_code = 503
