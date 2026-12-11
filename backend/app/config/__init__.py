"""Конфигурация бэкенда, разложенная по доменам."""

from app.config.base_settings import (
    BACKEND_DIR,
    PROJECT_ROOT,
    BackendSettings,
    BaseEnvSettings,
)
from app.config.chat import ChatSettings
from app.config.database import DatabaseNotConfiguredError, DatabaseSettings, QdrantMode
from app.config.embedding import DEFAULT_DIMENSION, DEFAULT_MODEL_ID, EmbeddingSettings
from app.config.gigachat import GigaChatSettings
from app.config.llm import LLMProvider, LLMSettings, StructuredMethod
from app.config.settings import Settings, get_settings
from app.config.tracing import TracingSettings

__all__ = [
    "BACKEND_DIR",
    "DEFAULT_DIMENSION",
    "DEFAULT_MODEL_ID",
    "PROJECT_ROOT",
    "BackendSettings",
    "BaseEnvSettings",
    "ChatSettings",
    "DatabaseNotConfiguredError",
    "DatabaseSettings",
    "EmbeddingSettings",
    "GigaChatSettings",
    "LLMProvider",
    "LLMSettings",
    "QdrantMode",
    "Settings",
    "StructuredMethod",
    "TracingSettings",
    "get_settings",
]
