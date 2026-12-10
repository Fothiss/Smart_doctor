"""Настройки LLM-провайдера и клиента GigaChat."""

from enum import StrEnum

from pydantic import Field, SecretStr

from app.config.gigachat import GigaChatSettings


class LLMProvider(StrEnum):
    """Провайдер LLM; выбирается переменной ``LLM_PROVIDER``."""

    GIGACHAT = "gigachat"
    DEEPSEEK = "deepseek"


class StructuredMethod(StrEnum):
    """Способ получить от модели ответ по схеме."""

    FUNCTION_CALLING = "function_calling"
    JSON_SCHEMA = "json_schema"


class LLMSettings(GigaChatSettings):
    """Провайдер LLM, модели и учётные данные GigaChat."""

    llm_provider: LLMProvider = Field(
        default=LLMProvider.GIGACHAT,
        validation_alias="LLM_PROVIDER",
        description="Провайдер LLM: gigachat или deepseek",
    )
    gigachat_model: str = Field(
        default="GigaChat-3-Ultra",
        validation_alias="GIGACHAT_MODEL",
        description="Модель, которая отвечает на вопрос",
    )
    gigachat_rewrite_model: str = Field(
        default="GigaChat-2",
        validation_alias="GIGACHAT_REWRITE_MODEL",
        description="Модель переписывания запроса: задача проще, ответ дешевле",
    )
    gigachat_structured_method: StructuredMethod = Field(
        default=StructuredMethod.FUNCTION_CALLING,
        validation_alias="GIGACHAT_STRUCTURED_METHOD",
        description="Как передаётся схема ответа: function_calling или json_schema",
    )
    deepseek_api_key: SecretStr | None = Field(
        default=None,
        validation_alias="DEEPSEEK_API_KEY",
        description="API-ключ DeepSeek",
    )
