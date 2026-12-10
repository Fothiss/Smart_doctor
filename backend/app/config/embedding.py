"""Настройки модели эмбеддингов cloud.ru.

Векторы считает внешний сервис по OpenAI-совместимому API, поэтому здесь только имя
модели, размерность, размер порции, инструкция запроса и доступ к шлюзу. Ключ и TLS
чата не используются: у эмбеддингов свой ключ ``CLOUD_API_KEY``.
"""

from pydantic import Field, SecretStr, field_validator

from app.config.base_settings import BaseEnvSettings

DEFAULT_MODEL_ID = "ai-sage/Giga-Embeddings-instruct-3B"
"""Модель эмбеддингов по умолчанию: 2048 измерений, контекст 4096 токенов."""

DEFAULT_DIMENSION = 2048
"""Размерность вектора модели по умолчанию."""

DEFAULT_BASE_URL = "https://foundation-models.api.cloud.ru/v1"
"""OpenAI-совместимый адрес Foundation Models."""

DEFAULT_INSTRUCTION = (
    "Дан пункт врачебного протокола, необходимо найти абзац клинической рекомендации, "
    "который его покрывает"
)
"""Инструкция поискового запроса: документы кодируются без неё."""


class EmbeddingSettings(BaseEnvSettings):
    """Модель эмбеддингов и параметры обращений к сервису.

    Размерность объявлена явно: она сверяется с коллекцией векторного хранилища и с
    длиной пришедшего вектора, и расхождение обязано падать ошибкой, а не подставлять
    чужие векторы.
    """

    model_id: str = Field(
        default=DEFAULT_MODEL_ID,
        validation_alias="EMBEDDING_MODEL",
        description="Имя модели в API: попадает в метаданные клинрека и в запрос",
    )
    dimension: int = Field(
        default=DEFAULT_DIMENSION,
        ge=1,
        validation_alias="EMBEDDING_DIM",
        description="Размерность вектора: сверяется с коллекцией Qdrant и с ответом",
    )
    batch_size: int = Field(
        default=32,
        ge=1,
        validation_alias="EMBEDDING_BATCH_SIZE",
        description="Сколько фрагментов уходит в сервис за один запрос",
    )
    query_instruction: str = Field(
        default=DEFAULT_INSTRUCTION,
        validation_alias="EMBEDDING_QUERY_INSTRUCTION",
        description="Инструкция запроса: документы кодируются без неё",
    )
    api_key: SecretStr | None = Field(
        default=None,
        validation_alias="CLOUD_API_KEY",
        description="API-ключ cloud.ru: проверяется при первом обращении",
    )
    base_url: str = Field(
        default=DEFAULT_BASE_URL,
        validation_alias="EMBEDDING_BASE_URL",
        description="Базовый адрес OpenAI-совместимого API",
    )
    timeout: float = Field(
        default=60.0,
        gt=0,
        validation_alias="EMBEDDING_TIMEOUT",
        description="Таймаут запроса к сервису эмбеддингов в секундах",
    )
    max_retries: int = Field(
        default=3,
        ge=0,
        validation_alias="EMBEDDING_MAX_RETRIES",
        description="Повторы на 408, 429 и 5xx внутри клиента",
    )

    @field_validator("query_instruction")
    @classmethod
    def _require_instruction(cls, value: str) -> str:
        """Пустая инструкция меняет формат запроса и тихо ухудшает поиск."""
        instruction = value.strip()
        if not instruction:
            raise ValueError("query instruction must not be empty")
        return instruction

    def build_query(self, text: str) -> str:
        """Собрать запрос в формате, на котором обучалась модель."""
        return f"Instruct: {self.query_instruction}\nQuery: {text}"
