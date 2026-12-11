"""Настройки трейсинга запусков чата в LangSmith."""

import logging
import os

from pydantic import Field, SecretStr

from app.config.base_settings import BaseEnvSettings

logger = logging.getLogger(__name__)


class TracingSettings(BaseEnvSettings):
    """Куда и включать ли отправку трейсов."""

    enabled: bool = Field(
        default=False,
        validation_alias="LANGSMITH_TRACING",
        description="Отправлять ли трейсы; по умолчанию выключено",
    )
    api_key: SecretStr | None = Field(
        default=None,
        validation_alias="LANGSMITH_API_KEY",
        description="Ключ LangSmith: без него трейсы не отправляются",
    )
    project: str = Field(
        default="smart-doctor",
        validation_alias="LANGSMITH_PROJECT",
        description="Имя проекта в трейсере, куда попадают запуски",
    )
    endpoint: str | None = Field(
        default=None,
        validation_alias="LANGSMITH_ENDPOINT",
        description="Адрес трейсера; пусто — адрес по умолчанию",
    )

    @property
    def active(self) -> bool:
        """Трейсинг включается только вместе с ключом."""
        return self.enabled and self.api_key is not None

    def apply(self) -> bool:
        """Перенести настройки в окружение: SDK читает его, а файл .env разбирает pydantic.

        Ключ и проект переносятся всегда: они нужны и тем, кто только публикует датасет.
        Флаг отправки трейсов выставляется лишь при включённом трейсинге.
        """
        if self.api_key is None:
            return False
        os.environ.setdefault("LANGSMITH_API_KEY", self.api_key.get_secret_value())
        os.environ.setdefault("LANGSMITH_PROJECT", self.project)
        if self.endpoint:
            os.environ.setdefault("LANGSMITH_ENDPOINT", self.endpoint)
        if not self.enabled:
            return False
        os.environ.setdefault("LANGSMITH_TRACING", "true")
        logger.info("LangSmith tracing is enabled for project %s", self.project)
        return True
