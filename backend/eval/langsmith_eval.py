"""Эксперимент по датасету LangSmith: метрики извлечения фрагментов.

Поисковые тезисы берутся из готового отчёта локального прогона, поэтому цифры эксперимента
и отчёта совпадают по построению, а прогон не тратит вызовы модели.
"""

import argparse
import asyncio
import json
import sys
import tomllib
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any
from uuid import UUID

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from langsmith import aevaluate
from run import RECALL_KS, SEARCH_LIMIT, mrr_of, ranks_of, recall_of

from app.application.retrieval import fit_budget
from app.config import Settings, get_settings
from app.domain.ports import Embedder
from app.infrastructure.embeddings import build_embedder
from app.infrastructure.vector_store import ChunkVectorStore

EVAL_DIR = Path(__file__).resolve().parent
CASES_PATH = EVAL_DIR / "cases.toml"
REPORTS_DIR = EVAL_DIR / "reports"
HIT_K = 8


def report_expressions(path: Path) -> dict[str, str]:
    """Тезис каждого кейса из готового отчёта: его и проверяем в эксперименте."""
    report = json.loads(path.read_text(encoding="utf-8"))
    return {case["id"]: case["expression"] for case in report.get("cases", [])}


def case_index(path: Path) -> dict[tuple[str, tuple[str, ...]], str]:
    """Сопоставить вход кейса (вопрос и история) с его идентификатором."""
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    index: dict[tuple[str, tuple[str, ...]], str] = {}
    for case in data.get("cases", []):
        history = tuple(message["text"] for message in case.get("history", []))
        index[(case["question"], history)] = case["id"]
    return index


def expressions_by_input(
    cases: dict[tuple[str, tuple[str, ...]], str], expressions: dict[str, str]
) -> dict[tuple[str, tuple[str, ...]], str]:
    """Связать вход кейса с тезисом из отчёта."""
    return {
        key: expressions[case_id] for key, case_id in cases.items() if case_id in expressions
    }


def input_key(inputs: dict[str, Any]) -> tuple[str, tuple[str, ...]]:
    """Ключ кейса по входу примера."""
    return inputs.get("question", ""), tuple(
        message.get("text", "") for message in inputs.get("history", [])
    )


def retrieval_target(
    embedder: Embedder,
    store: ChunkVectorStore,
    guideline_id: UUID,
    expressions: dict[tuple[str, tuple[str, ...]], str],
    top_k: int,
    max_context_chars: int,
) -> Callable[[dict[str, Any]], Awaitable[dict[str, Any]]]:
    """Поиск по тезису кейса: функция, а не объект — LangSmith ждёт корутинную функцию."""

    async def target(inputs: dict[str, Any]) -> dict[str, Any]:
        expression = expressions.get(input_key(inputs), inputs.get("question", ""))
        vector = await embedder.encode_query(expression)
        found = await store.search(vector, [guideline_id], max(top_k, SEARCH_LIMIT))
        kept = fit_budget(found, max_context_chars)
        return {
            "expression": expression,
            "chunk_ids": [str(item.chunk.chunk_id) for item in found],
            "kept_ids": [str(item.chunk.chunk_id) for item in kept],
        }

    return target


def _expected(example: Any) -> list[str]:
    """Ожидаемые фрагменты кейса."""
    outputs = getattr(example, "outputs", None) or {}
    return list(outputs.get("expect_chunk_ids") or [])


def _found(run: Any) -> list[str]:
    """Ранжированная выдача эксперимента."""
    outputs = getattr(run, "outputs", None) or {}
    return list(outputs.get("chunk_ids") or [])


def hit_at(k: int = HIT_K) -> Any:
    """Попал ли ожидаемый фрагмент в контекст после бюджета."""

    def evaluator(run: Any, example: Any) -> dict[str, Any]:
        expected = _expected(example)
        if not expected:
            return {"key": f"hit@{k}", "score": None}
        outputs = getattr(run, "outputs", None) or {}
        kept = set(outputs.get("kept_ids") or [])
        return {"key": f"hit@{k}", "score": 1.0 if kept & set(expected) else 0.0}

    return evaluator


def recall_at(k: int) -> Any:
    """Доля ожидаемых фрагментов в первых `k` позициях выдачи."""

    def evaluator(run: Any, example: Any) -> dict[str, Any]:
        expected = _expected(example)
        if not expected:
            return {"key": f"recall@{k}", "score": None}
        return {"key": f"recall@{k}", "score": recall_of(ranks_of(expected, _found(run)), k)}

    return evaluator


def mean_reciprocal_rank() -> Any:
    """Обратный ранг первого найденного ожидаемого фрагмента."""

    def evaluator(run: Any, example: Any) -> dict[str, Any]:
        expected = _expected(example)
        if not expected:
            return {"key": "mrr", "score": None}
        return {"key": "mrr", "score": mrr_of(ranks_of(expected, _found(run)))}

    return evaluator


def evaluators() -> list[Any]:
    """Набор оценок: попадание и качество ранжирования."""
    return [hit_at(HIT_K), *(recall_at(k) for k in RECALL_KS), mean_reciprocal_rank()]


async def run_experiment(args: argparse.Namespace) -> None:
    """Открыть хранилище, прогнать эксперимент и закрыть его."""
    settings = get_settings()
    if settings.tracing.api_key is None:
        raise SystemExit("LANGSMITH_API_KEY is not set: заполните .env")
    settings.tracing.apply()
    chat = settings.chat
    top_k = chat.top_k if args.top_k is None else args.top_k
    max_context = chat.max_context_chars if args.max_context is None else args.max_context

    report_path = REPORTS_DIR / f"{args.report}.json"
    if not report_path.exists():
        raise SystemExit(f"report {report_path} does not exist")
    guideline_id = _guideline_id(settings, report_path)
    expressions = expressions_by_input(
        case_index(Path(args.cases)), report_expressions(report_path)
    )

    embedder = build_embedder(settings.embedding)
    store = await ChunkVectorStore.build(settings.database, settings.embedding.dimension)
    try:
        target = retrieval_target(
            embedder=embedder,
            store=store,
            guideline_id=guideline_id,
            expressions=expressions,
            top_k=top_k,
            max_context_chars=max_context,
        )
        results = await aevaluate(
            target,
            data=args.dataset,
            evaluators=evaluators(),
            experiment_prefix=args.experiment,
            description=f"Retrieval on {args.report}, top_k={top_k}",
        )
    finally:
        await store.close()
    print(f"Experiment {results.experiment_name}: report {args.report}, top_k={top_k}")


def _guideline_id(settings: Settings, report_path: Path) -> UUID:
    """Клинрек отчёта: с другим документом ожидаемые фрагменты не совпадут."""
    report = json.loads(report_path.read_text(encoding="utf-8"))
    model = report.get("embedding_model")
    if model and model != settings.embedding.model_id:
        print(f"warning: report uses {model}, settings use {settings.embedding.model_id}")
    return UUID(report["guideline_id"])


def main() -> None:
    """Точка входа эксперимента."""
    parser = argparse.ArgumentParser(description="LangSmith experiment over the chat dataset")
    parser.add_argument("--dataset", default="chat-retrieval", help="имя датасета")
    parser.add_argument("--report", default="cloudru", help="отчёт с тезисами: reports/<name>.json")
    parser.add_argument("--cases", default=str(CASES_PATH), help="путь к cases.toml")
    parser.add_argument("--top-k", type=int, default=None, help="переопределить CHAT_TOP_K")
    parser.add_argument("--max-context", type=int, default=None, help="бюджет контекста")
    parser.add_argument("--experiment", default="chat-retrieval", help="префикс эксперимента")
    asyncio.run(run_experiment(parser.parse_args()))


if __name__ == "__main__":
    main()
