"""Клиент эмбеддингов cloud.ru."""

import logging
from collections.abc import Sequence

from openai import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AsyncOpenAI,
    AuthenticationError,
    OpenAIError,
    PermissionDeniedError,
    RateLimitError,
)

from app.config.embedding import EmbeddingSettings
from app.domain.ports import Embedder, EmbeddingResult
from app.infrastructure.errors import EmbeddingAuthError, EmbeddingError

logger = logging.getLogger(__name__)


def _check_texts(texts: Sequence[str]) -> list[str]:
    """Проверить вход и вернуть его списком."""
    prepared = list(texts)
    if not prepared:
        raise EmbeddingError("no texts to encode")
    for position, text in enumerate(prepared):
        if not text.strip():
            raise EmbeddingError(f"text at position {position} is empty")
    return prepared


def _sort_by_index(items: Sequence[object], expected: int) -> list[list[float]]:
    """Разложить векторы по индексам ответа и вернуть их в порядке входа."""
    ordered: dict[int, list[float]] = {}
    for item in items:
        index = getattr(item, "index", None)
        vector = getattr(item, "embedding", None)
        if not isinstance(index, int) or not isinstance(vector, list):
            raise EmbeddingError("embedding response has an unreadable item")
        if index in ordered:
            raise EmbeddingError(f"embedding response repeats index {index}")
        ordered[index] = vector
    missing = sorted(set(range(expected)) - ordered.keys())
    if missing:
        raise EmbeddingError(f"embedding response misses items: {missing}")
    extra = sorted(ordered.keys() - set(range(expected)))
    if extra:
        raise EmbeddingError(f"embedding response has unexpected items: {extra}")
    return [ordered[index] for index in range(expected)]


def _tokens(response: object) -> int:
    """Токены запроса из ``usage``: у шлюза их считает сервис, а не мы."""
    usage = getattr(response, "usage", None)
    for name in ("prompt_tokens", "total_tokens"):
        value = getattr(usage, name, None)
        if isinstance(value, int):
            return value
    return 0


def _mentions_invalid_key(error: APIStatusError) -> bool:
    """Отказ вызван отклонённым ключом, а не ошибкой в запросе."""
    body = getattr(error, "body", None)
    message = body.get("message") if isinstance(body, dict) else body
    return isinstance(message, str) and "api key" in message.lower()


def _translate(error: OpenAIError) -> EmbeddingError:
    """Перевести отказ клиента в ошибку эмбеддинга, не раскрывая тело ответа."""
    if isinstance(error, (AuthenticationError, PermissionDeniedError)):
        return EmbeddingAuthError(
            f"cloud.ru rejected the API key or model access: {error.status_code}"
        )
    if isinstance(error, APIStatusError) and _mentions_invalid_key(error):
        return EmbeddingAuthError(f"cloud.ru rejected the API key: {error.status_code}")
    if isinstance(error, APITimeoutError):
        return EmbeddingError("embedding request timed out")
    if isinstance(error, APIConnectionError):
        return EmbeddingError("embedding service is unreachable")
    if isinstance(error, APIStatusError):
        if isinstance(error, RateLimitError) or error.status_code >= 500:
            return EmbeddingError(
                f"embedding service is unavailable after retries: {error.status_code}"
            )
        return EmbeddingError(f"embedding service rejected the request: {error.status_code}")
    return EmbeddingError(f"embedding request failed: {type(error).__name__}")


class CloudRuEmbedder:
    """Эмбеддинги через OpenAI-совместимый API cloud.ru."""

    def __init__(self, settings: EmbeddingSettings) -> None:
        self._settings = settings
        self._client: AsyncOpenAI | None = None

    @property
    def dimension(self) -> int:
        """Размерность вектора из настроек."""
        return self._settings.dimension

    @property
    def model_id(self) -> str:
        """Идентификатор модели из настроек."""
        return self._settings.model_id

    def _load(self) -> AsyncOpenAI:
        """Создать клиент один раз за время жизни процесса."""
        if self._client is not None:
            return self._client
        settings = self._settings
        if settings.api_key is None:
            raise EmbeddingAuthError("CLOUD_API_KEY is not set")
        self._client = AsyncOpenAI(
            api_key=settings.api_key.get_secret_value(),
            base_url=settings.base_url,
            timeout=settings.timeout,
            max_retries=settings.max_retries,
        )
        logger.info("Embedding model: %s", settings.model_id)
        return self._client

    async def _request(self, texts: list[str]) -> object:
        """Один запрос к сервису эмбеддингов с переводом отказов."""
        client = self._load()
        try:
            return await client.embeddings.create(model=self._settings.model_id, input=texts)
        except OpenAIError as exc:
            raise _translate(exc) from exc

    async def encode_documents(self, texts: Sequence[str]) -> EmbeddingResult:
        """Кодировать документы: инструкция к ним не добавляется."""
        prepared = _check_texts(texts)
        response = await self._request(prepared)
        model = getattr(response, "model", None)
        if model is not None and model != self._settings.model_id:
            raise EmbeddingError(
                f"embedding service answered with model {model}, "
                f"but {self._settings.model_id} was requested"
            )
        items = getattr(response, "data", None)
        if not isinstance(items, list) or not items:
            raise EmbeddingError("embedding response has no data")
        vectors = _sort_by_index(items, len(prepared))
        for vector in vectors:
            if len(vector) != self._settings.dimension:
                raise EmbeddingError(
                    f"embedding service returned a {len(vector)}-dimensional vector, "
                    f"but {self._settings.dimension} is configured"
                )
        return EmbeddingResult(vectors=vectors, tokens=_tokens(response))

    async def encode_query(self, text: str) -> list[float]:
        """Кодировать запрос: инструкция добавляется ровно один раз."""
        result = await self.encode_documents([self._settings.build_query(text)])
        return result.vectors[0]

    async def aclose(self) -> None:
        """Освободить HTTP-клиент."""
        if self._client is not None:
            await self._client.close()
            self._client = None


def build_embedder(settings: EmbeddingSettings) -> Embedder:
    """Собрать эмбеддер из настроек."""
    return CloudRuEmbedder(settings)
