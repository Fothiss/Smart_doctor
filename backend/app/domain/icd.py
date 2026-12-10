"""Правила кодов МКБ-10: проверка формата, нормализация и сопоставление."""

import re
from collections.abc import Iterable

from app.domain.errors import InvalidIcdCodeError

ICD_CODE_PATTERN = r"^[A-Z]\d{2}(\.\d{1,2})?$"
_CODE = re.compile(ICD_CODE_PATTERN)
ICD_CODE_EXAMPLE = "I10"


def normalize_code(raw: str) -> str:
    """Привести код к каноническому виду: обрезать края и поднять регистр."""
    code = raw.strip().upper()
    if not _CODE.fullmatch(code):
        raise InvalidIcdCodeError(raw)
    return code


def normalize_codes(raw_codes: Iterable[str]) -> tuple[str, ...]:
    """Нормализовать коды и убрать повторы, сохранив порядок первого появления."""
    unique: dict[str, None] = {}
    for raw in raw_codes:
        if not raw.strip():
            continue
        unique.setdefault(normalize_code(raw), None)
    return tuple(unique)


def matches_icd(stored: str, query: str) -> bool:
    """Совпадает ли код клинрека с кодом-фильтром с учётом уточнения."""
    return stored == query or stored.startswith(f"{query}.") or query.startswith(f"{stored}.")
