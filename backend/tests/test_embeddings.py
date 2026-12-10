"""Проверки клиента эмбеддингов cloud.ru: порядок векторов, сверки и отказы."""

from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from openai import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AuthenticationError,
    BadRequestError,
    InternalServerError,
    PermissionDeniedError,
    RateLimitError,
)

from app.config import EmbeddingSettings
from app.infrastructure.embeddings import (
    CloudRuEmbedder,
    EmbeddingAuthError,
    EmbeddingError,
    EmbeddingResult,
    build_embedder,
)

DIMENSION = 4
"""Размерность подменённых векторов: настоящие 2048 в тестах не нужны."""

MODEL = "ai-sage/Giga-Embeddings-instruct-3B"
INSTRUCTION = "Найди абзац"

ENDPOINT = "https://foundation-models.api.cloud.ru/v1/embeddings"


def _response(items: list[Any], model: str | None = MODEL, usage: Any = None) -> SimpleNamespace:
    """Ответ сервиса в форме, которую отдаёт SDK."""
    return SimpleNamespace(
        data=items,
        model=model,
        usage=usage if usage is not None else SimpleNamespace(prompt_tokens=5),
    )


def _item(index: int, vector: list[float]) -> SimpleNamespace:
    """Один элемент ответа."""
    return SimpleNamespace(index=index, embedding=vector)


def _error(cls: type[Exception], status: int, body: Any = None) -> Exception:
    """Ошибка SDK с телом ответа, которое не должно попасть в причину."""
    payload = {"error": "payload"} if body is None else body
    request = httpx.Request("POST", ENDPOINT)
    response = httpx.Response(status, request=request, json=payload)
    return cls("request failed", response=response, body=payload)


class FakeClient:
    """Подмена клиента cloud.ru: помнит запросы и отдаёт заданный ответ."""

    def __init__(self, response: Any) -> None:
        self.response = response
        self.calls: list[tuple[list[str], str]] = []
        self.embeddings = self

    async def create(self, model: str, input: list[str]) -> Any:
        """Запомнить аргументы и вернуть заготовленный ответ."""
        self.calls.append((list(input), model))
        if isinstance(self.response, BaseException):
            raise self.response
        return self.response


def _settings(**overrides: Any) -> EmbeddingSettings:
    """Настройки без обращения к окружению."""
    values: dict[str, Any] = {
        "dimension": DIMENSION,
        "model_id": MODEL,
        "query_instruction": INSTRUCTION,
        "api_key": "test-key",
    }
    values.update(overrides)
    return EmbeddingSettings(**values)


def _vector(value: float) -> list[float]:
    """Вектор нужной тестовой размерности."""
    return [value] * DIMENSION


def _embedder(response: Any, **overrides: Any) -> tuple[CloudRuEmbedder, FakeClient]:
    """Эмбеддер с подменённым клиентом."""
    embedder = CloudRuEmbedder(_settings(**overrides))
    client = FakeClient(response)
    embedder._client = client  # type: ignore[assignment]
    return embedder, client


async def test_documents_are_returned_in_request_order() -> None:
    """Векторы раскладываются по `index`, а не по порядку элементов в ответе."""
    response = _response([_item(1, _vector(2.0)), _item(0, _vector(1.0))])
    embedder, client = _embedder(response)

    result = await embedder.encode_documents(["первый", "второй"])

    assert result.vectors == [_vector(1.0), _vector(2.0)]
    assert client.calls == [(["первый", "второй"], MODEL)]


async def test_tokens_come_from_usage() -> None:
    """Стоимость запроса берётся из `usage.prompt_tokens`."""
    response = _response([_item(0, _vector(1.0))], usage=SimpleNamespace(prompt_tokens=18))
    embedder, _ = _embedder(response)

    result = await embedder.encode_documents(["а"])

    assert result == EmbeddingResult(vectors=[_vector(1.0)], tokens=18)


async def test_tokens_fall_back_to_total_tokens() -> None:
    """Если шлюз не отдал `prompt_tokens`, берётся `total_tokens`."""
    response = _response([_item(0, _vector(1.0))], usage=SimpleNamespace(total_tokens=9))
    embedder, _ = _embedder(response)

    assert (await embedder.encode_documents(["а"])).tokens == 9


async def test_query_gets_exactly_one_prefix() -> None:
    """Запрос получает ровно один шаблон, документы — ни одного.

    Двойной префикс не падает и не логируется: он просто тихо ухудшает поиск, поэтому
    проверяется отдельно.
    """
    single = _response([_item(0, _vector(1.0))])
    embedder, client = _embedder(single)

    await embedder.encode_documents(["фрагмент клинрека"])
    await embedder.encode_query("жалобы пациента")

    assert client.calls[0][0] == ["фрагмент клинрека"]
    assert client.calls[1][0] == [f"Instruct: {INSTRUCTION}\nQuery: жалобы пациента"]
    assert client.calls[1][0][0].count("Instruct:") == 1


@pytest.mark.parametrize("texts", [[], [""], ["   "], ["нормально", ""]])
async def test_empty_text_is_rejected_before_the_request(texts: list[str]) -> None:
    """Пустой фрагмент — отказ до обращения к сервису, а не вектор из служебных токенов."""
    embedder, client = _embedder(_response([_item(0, _vector(1.0))]))

    with pytest.raises(EmbeddingError):
        await embedder.encode_documents(texts)

    assert client.calls == []


async def test_empty_text_position_is_reported_without_the_text() -> None:
    """Причина называет позицию в порции и не содержит текста фрагмента."""
    embedder, _ = _embedder(_response([]))

    with pytest.raises(EmbeddingError) as error:
        await embedder.encode_documents(["секретный текст пациента", "  "])

    assert "position 1" in str(error.value)
    assert "секретный текст" not in str(error.value)


async def test_missing_index_is_rejected() -> None:
    """Ответ без части элементов не превращается в дырявый список векторов."""
    embedder, _ = _embedder(_response([_item(0, _vector(1.0))]))

    with pytest.raises(EmbeddingError, match="misses"):
        await embedder.encode_documents(["первый", "второй"])


async def test_repeated_index_is_rejected() -> None:
    """Повтор индекса означает, что векторы нельзя сопоставить с фрагментами."""
    embedder, _ = _embedder(_response([_item(0, _vector(1.0)), _item(0, _vector(2.0))]))

    with pytest.raises(EmbeddingError, match="repeats"):
        await embedder.encode_documents(["первый", "второй"])


async def test_unexpected_model_is_rejected() -> None:
    """Векторы чужой модели не попадают в метаданные клинрека как свои."""
    embedder, _ = _embedder(_response([_item(0, _vector(1.0))], model="other-model"))

    with pytest.raises(EmbeddingError, match="other-model"):
        await embedder.encode_documents(["фрагмент"])


async def test_unexpected_dimension_is_rejected() -> None:
    """Вектор другой размерности не доходит до хранилища."""
    embedder, _ = _embedder(_response([_item(0, [0.1, 0.2])]))

    with pytest.raises(EmbeddingError, match="2-dimensional"):
        await embedder.encode_documents(["фрагмент"])


async def test_empty_response_data_is_rejected() -> None:
    """Ответ без элементов — отказ, а не пустой список векторов."""
    embedder, _ = _embedder(_response([]))

    with pytest.raises(EmbeddingError, match="no data"):
        await embedder.encode_documents(["фрагмент"])


async def test_rejected_key_is_reported_as_auth_error() -> None:
    """Отклонённый ключ — отдельный класс ошибки."""
    embedder, _ = _embedder(_error(AuthenticationError, 401))

    with pytest.raises(EmbeddingAuthError, match="401"):
        await embedder.encode_documents(["фрагмент"])


async def test_forbidden_model_access_is_auth_error() -> None:
    """Нет доступа к модели — тоже отказ в авторизации, а не ошибка запроса."""
    embedder, _ = _embedder(_error(PermissionDeniedError, 403))

    with pytest.raises(EmbeddingAuthError, match="403"):
        await embedder.encode_documents(["фрагмент"])


async def test_rate_limit_is_reported_as_unavailable() -> None:
    """Исчерпанные повторы по 429 выглядят как недоступность сервиса."""
    embedder, _ = _embedder(_error(RateLimitError, 429))

    with pytest.raises(EmbeddingError, match="unavailable"):
        await embedder.encode_documents(["фрагмент"])


async def test_server_error_is_reported_as_unavailable() -> None:
    """5xx после повторов — недоступность сервиса."""
    embedder, _ = _embedder(_error(InternalServerError, 500))

    with pytest.raises(EmbeddingError, match="unavailable"):
        await embedder.encode_documents(["фрагмент"])


async def test_invalid_key_on_bad_request_is_auth_error() -> None:
    """Неверный ключ cloud.ru приходит как `400` с сообщением «invalid api key»."""
    embedder, _ = _embedder(
        _error(BadRequestError, 400, body={"message": "invalid api key secret"})
    )

    with pytest.raises(EmbeddingAuthError, match="400"):
        await embedder.encode_documents(["фрагмент"])


async def test_bad_request_is_not_auth_error() -> None:
    """Ошибка в теле запроса остаётся ошибкой запроса, а не отказом в доступе."""
    embedder, _ = _embedder(_error(BadRequestError, 400))

    with pytest.raises(EmbeddingError) as caught:
        await embedder.encode_documents(["фрагмент"])

    assert not isinstance(caught.value, EmbeddingAuthError)


async def test_timeout_is_reported() -> None:
    """Таймаут называется таймаутом, а не общей недоступностью."""
    embedder, _ = _embedder(APITimeoutError(request=httpx.Request("POST", ENDPOINT)))

    with pytest.raises(EmbeddingError, match="timed out"):
        await embedder.encode_documents(["фрагмент"])


async def test_connection_error_is_reported() -> None:
    """Недоступная сеть — сбой транспорта."""
    embedder, _ = _embedder(APIConnectionError(request=httpx.Request("POST", ENDPOINT)))

    with pytest.raises(EmbeddingError, match="unreachable"):
        await embedder.encode_documents(["фрагмент"])


async def test_missing_key_fails_on_first_use() -> None:
    """Без ключа отказ выдаётся при первом обращении, а не при сборке приложения."""
    embedder = CloudRuEmbedder(_settings(api_key=None))

    with pytest.raises(EmbeddingAuthError, match="CLOUD_API_KEY"):
        await embedder.encode_documents(["фрагмент"])


def test_build_embedder_uses_settings() -> None:
    """Фабрика отдаёт эмбеддер с моделью и размерностью из настроек."""
    embedder = build_embedder(_settings())

    assert embedder.model_id == MODEL
    assert embedder.dimension == DIMENSION
    assert isinstance(embedder, CloudRuEmbedder)


async def test_error_does_not_leak_response_body() -> None:
    """Причина отказа хранит только код, а не тело ответа сервиса."""
    embedder, _ = _embedder(_error(APIStatusError, 500, body={"error": "internal payload"}))

    with pytest.raises(EmbeddingError) as caught:
        await embedder.encode_documents(["фрагмент"])

    assert "internal payload" not in str(caught.value)
