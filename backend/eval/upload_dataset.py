"""Публикация эталонного набора чата как датасета LangSmith.

Вход примера — вопрос и окно истории кейса, ожидания лежат в выходе и метаданных.
Идентификатор примера выводится из идентификатора кейса, поэтому повторная публикация
обновляет примеры, а не добавляет дубли.
"""

import argparse
import json
import sys
import tomllib
from pathlib import Path
from typing import Any
from uuid import NAMESPACE_URL, uuid5

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from langsmith import Client

from app.config import get_settings

EVAL_DIR = Path(__file__).resolve().parent
CASES_PATH = EVAL_DIR / "cases.toml"
DATASET_NAME = "chat-retrieval"


def load_cases(path: Path) -> tuple[str, list[dict[str, Any]]]:
    """Прочитать набор: идентификатор клинрека и кейсы как есть."""
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    guideline_id = data.get("guideline_id")
    if not guideline_id:
        raise SystemExit(f"{path}: guideline_id is required")
    return guideline_id, list(data.get("cases", []))


def example_id(case_id: str) -> str:
    """Устойчивый идентификатор примера: повторная публикация обновляет тот же пример."""
    return str(uuid5(NAMESPACE_URL, f"smart-doctor/{DATASET_NAME}/{case_id}"))


def example(case: dict[str, Any], guideline_id: str) -> dict[str, Any]:
    """Собрать пример датасета для одного кейса."""
    return {
        "id": example_id(case["id"]),
        "inputs": {
            "question": case["question"],
            "history": list(case.get("history", [])),
        },
        "outputs": {
            "expect_expression": list(case.get("expect_expression", [])),
            "expect_chunk_ids": list(case.get("expect_chunk_ids", [])),
            "kind": case.get("kind", "answerable"),
        },
        "metadata": {
            "case_id": case["id"],
            "guideline_id": guideline_id,
            "kind": case.get("kind", "answerable"),
        },
    }


def examples_of(guideline_id: str, cases: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Собрать все примеры набора."""
    return [example(case, guideline_id) for case in cases]


def publish(client: Client, dataset_name: str, examples: list[dict[str, Any]]) -> tuple[int, int]:
    """Записать примеры: существующие обновляются, новые добавляются."""
    if not client.has_dataset(dataset_name=dataset_name):
        client.create_dataset(
            dataset_name=dataset_name,
            description="Эталонный набор чата: поисковый тезис и ожидаемые фрагменты клинрека",
        )
    existing = {
        str(item.id) for item in client.list_examples(dataset_name=dataset_name, limit=1000)
    }
    fresh = [item for item in examples if item["id"] not in existing]
    changed = [item for item in examples if item["id"] in existing]
    if fresh:
        client.create_examples(dataset_name=dataset_name, examples=fresh)
    if changed:
        client.update_examples(dataset_name=dataset_name, updates=changed)
    return len(fresh), len(changed)


def main() -> None:
    """Опубликовать набор и напечатать итог."""
    parser = argparse.ArgumentParser(description="Publish the chat golden set to LangSmith")
    parser.add_argument("--dataset", default=DATASET_NAME, help="имя датасета в трейсере")
    parser.add_argument("--cases", default=str(CASES_PATH), help="путь к cases.toml")
    parser.add_argument(
        "--dry-run", action="store_true", help="показать примеры, не обращаясь к трейсеру"
    )
    args = parser.parse_args()

    guideline_id, cases = load_cases(Path(args.cases))
    examples = examples_of(guideline_id, cases)
    if args.dry_run:
        print(json.dumps(examples, ensure_ascii=False, indent=2))
        return

    settings = get_settings()
    if settings.tracing.api_key is None:
        raise SystemExit("LANGSMITH_API_KEY is not set: заполните .env")
    settings.tracing.apply()

    client = Client()
    added, updated = publish(client, args.dataset, examples)
    print(
        f"{args.dataset}: {len(examples)} examples "
        f"({added} added, {updated} updated), guideline {guideline_id}"
    )


if __name__ == "__main__":
    main()
