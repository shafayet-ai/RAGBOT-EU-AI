import argparse
import json
import math
import statistics
import sys
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from langchain_core.documents import Document
from dotenv import load_dotenv

load_dotenv(PROJECT_ROOT / "backend" / ".env")

from root.rag_core import load_embeddings, load_rag_chain, load_retriever
from root.rag_retrieval import RetrievalMode, Reranker, evidence_id

DATASET_PATH = Path(__file__).with_name("cases.json")


def _load_cases() -> list[dict[str, Any]]:
    dataset = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    return [
        {
            **case,
            "input_language": language,
            "query": query,
            "response_language": "bn" if language == "bn" else "en",
        }
        for case in dataset["cases"]
        for language, query in case["queries"].items()
    ]


def _source_name(document: Any) -> str:
    return Path(str(document.metadata.get("source", ""))).name


def _section_matches(expected: str | None, actual: str | None) -> bool:
    if not expected:
        return True
    expected_parts = [
        " ".join(part.casefold().split()) for part in expected.split(">")
    ]
    actual_parts = [
        " ".join(part.casefold().split())
        for part in str(actual or "").split(">")
    ]
    return actual_parts[-len(expected_parts) :] == expected_parts


def _percentile(values: list[float], percentile: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    index = max(0, math.ceil(percentile * len(ordered)) - 1)
    return ordered[index]


def _select_answer_cases(
    cases: list[dict[str, Any]], limit: int
) -> list[dict[str, Any]]:
    strata = [
        (answerable, language)
        for language in ("en", "bn", "banglish")
        for answerable in (True, False)
    ]
    groups = {
        key: [
            case
            for case in cases
            if case["answerable"] == key[0]
            and case["input_language"] == key[1]
        ]
        for key in strata
    }
    selected = []
    while len(selected) < limit:
        added_case = False
        for key in strata:
            if groups[key]:
                selected.append(groups[key].pop(0))
                added_case = True
                if len(selected) == limit:
                    break
        if not added_case:
            break
    return selected


def evaluate_retrieval(
    cases: list[dict[str, Any]],
    mode: RetrievalMode,
    reranker: Reranker | None = None,
) -> dict[str, Any]:
    retriever = load_retriever()
    answerable_cases = [case for case in cases if case["answerable"]]
    source_hits = 0
    section_hits = 0
    reciprocal_ranks: list[float] = []
    latencies: list[float] = []
    unanswerable_retrieval_rate: list[bool] = []
    by_language: dict[str, dict[str, Any]] = {
        language: {
            "answerable_query_count": 0,
            "source_hits": 0,
            "section_hits": 0,
            "reciprocal_ranks": [],
            "latencies": [],
            "unanswerable_chunk_results": [],
        }
        for language in ("en", "bn", "banglish")
    }

    for case in cases:
        started = time.perf_counter()
        documents = retriever.retrieve(
            case["query"],
            mode=mode,
            top_k=6,
            candidate_k=20,
            reranker=reranker,
        )
        latency = time.perf_counter() - started
        latencies.append(latency)
        language_metrics = by_language[case["input_language"]]
        language_metrics["latencies"].append(latency)

        if not case["answerable"]:
            returned_chunks = bool(documents)
            unanswerable_retrieval_rate.append(returned_chunks)
            language_metrics["unanswerable_chunk_results"].append(
                returned_chunks
            )
            continue

        language_metrics["answerable_query_count"] += 1
        matching_ranks = [
            rank
            for rank, document in enumerate(documents, start=1)
            if _source_name(document) == case["gold_source"]
        ]
        if matching_ranks:
            source_hits += 1
            language_metrics["source_hits"] += 1
            reciprocal_rank = 1.0 / matching_ranks[0]
        else:
            reciprocal_rank = 0.0
        reciprocal_ranks.append(reciprocal_rank)
        language_metrics["reciprocal_ranks"].append(reciprocal_rank)
        if any(
            _source_name(document) == case["gold_source"]
            and _section_matches(
                case["gold_section"], document.metadata.get("section")
            )
            for document in documents
        ):
            section_hits += 1
            language_metrics["section_hits"] += 1

    total_answerable = len(answerable_cases)

    def summary(
        answerable_count: int,
        source_hit_count: int,
        section_hit_count: int,
        ranks: list[float],
        durations: list[float],
        unanswerable_results: list[bool],
    ) -> dict[str, Any]:
        return {
            "answerable_query_count": answerable_count,
            "source_recall_at_6": (
                source_hit_count / answerable_count if answerable_count else None
            ),
            "section_recall_at_6": (
                section_hit_count / answerable_count
                if answerable_count
                else None
            ),
            "mean_reciprocal_rank": statistics.mean(ranks) if ranks else None,
            "unanswerable_query_chunk_return_rate": (
                sum(unanswerable_results) / len(unanswerable_results)
                if unanswerable_results
                else None
            ),
            "latency_seconds": {
                "p50": _percentile(durations, 0.50),
                "p95": _percentile(durations, 0.95),
            },
        }

    return {
        "mode": mode,
        "query_count": len(cases),
        "answerable_query_count": total_answerable,
        **summary(
            total_answerable,
            source_hits,
            section_hits,
            reciprocal_ranks,
            latencies,
            unanswerable_retrieval_rate,
        ),
        "by_language": {
            language: summary(
                metrics["answerable_query_count"],
                metrics["source_hits"],
                metrics["section_hits"],
                metrics["reciprocal_ranks"],
                metrics["latencies"],
                metrics["unanswerable_chunk_results"],
            )
            for language, metrics in by_language.items()
        },
    }


def evaluate_answers(
    cases: list[dict[str, Any]], limit: int
) -> dict[str, Any]:
    selected_cases = _select_answer_cases(cases, limit)
    abstention_true_positive = 0
    abstention_false_positive = 0
    abstention_false_negative = 0
    citation_correct = 0
    citation_total = 0
    answerable_answered_count = 0
    unanswerable_citation_count = 0
    verified_claims = 0
    generated_claims = 0
    latencies: list[float] = []

    for case in selected_cases:
        preferred_language = (
            "বাংলা" if case["response_language"] == "bn" else "English"
        )
        started = time.perf_counter()
        result = load_rag_chain(preferred_language).invoke(
            {"input": case["query"]}
        )
        latencies.append(time.perf_counter() - started)
        expected_abstention = not case["answerable"]
        predicted_abstention = bool(result["abstained"])
        if expected_abstention and predicted_abstention:
            abstention_true_positive += 1
        elif predicted_abstention:
            abstention_false_positive += 1
        elif expected_abstention:
            abstention_false_negative += 1

        documents = {
            evidence_id(document): document
            for document in result["context"]
        }
        cited_documents = [
            documents[identifier]
            for identifier in result["citation_order"]
            if identifier in documents
        ]
        if case["answerable"]:
            citation_total += 1
            if not predicted_abstention:
                answerable_answered_count += 1
            if any(
                _source_name(document) == case["gold_source"]
                and _section_matches(
                    case["gold_section"], document.metadata.get("section")
                )
                and (
                    case["gold_page"] is None
                    or document.metadata.get("page") == case["gold_page"]
                )
                for document in cited_documents
            ):
                citation_correct += 1
        elif cited_documents:
            unanswerable_citation_count += 1

        generated_claims += int(result.get("draft_claim_count", 0))
        verified_claims += int(result.get("supported_claim_count", 0))

    precision_denominator = (
        abstention_true_positive + abstention_false_positive
    )
    recall_denominator = abstention_true_positive + abstention_false_negative
    return {
        "query_count": len(selected_cases),
        "answerable_query_count": sum(
            case["answerable"] for case in selected_cases
        ),
        "unanswerable_query_count": sum(
            not case["answerable"] for case in selected_cases
        ),
        "abstention_precision": (
            abstention_true_positive / precision_denominator
            if precision_denominator
            else None
        ),
        "abstention_recall": (
            abstention_true_positive / recall_denominator
            if recall_denominator
            else None
        ),
        "citation_source_section_accuracy": (
            citation_correct / answerable_answered_count
            if answerable_answered_count
            else None
        ),
        "answerable_answer_coverage": (
            answerable_answered_count / citation_total if citation_total else None
        ),
        "citation_source_section_success_rate": (
            citation_correct / citation_total if citation_total else None
        ),
        "unanswerable_citation_rate": (
            unanswerable_citation_count
            / (len(selected_cases) - citation_total)
            if len(selected_cases) > citation_total
            else None
        ),
        "verifier_supported_claim_rate": (
            verified_claims / generated_claims if generated_claims else None
        ),
        "groundedness_human_review": None,
        "latency_seconds": {
            "p50": _percentile(latencies, 0.50),
            "p95": _percentile(latencies, 0.95),
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Evaluate EU-AI retrieval modes on the reviewed multilingual cases."
    )
    parser.add_argument(
        "--reranker-model",
        help="Optional CrossEncoder model ID; loaded only for the reranker comparison.",
    )
    parser.add_argument(
        "--answers",
        action="store_true",
        help="Run Groq answer/abstention checks; each case uses generation and verification calls.",
    )
    parser.add_argument(
        "--answer-limit",
        type=int,
        default=10,
        help="Maximum number of answer cases to run when --answers is set (default: 10).",
    )
    args = parser.parse_args()
    if args.answers and args.answer_limit < 1:
        parser.error("--answer-limit must be greater than zero.")
    cases = _load_cases()
    results: dict[str, Any] = {
        "dataset_cases": len(cases) // 3,
        "query_variants": len(cases),
        "retrieval": [
            evaluate_retrieval(cases, mode)
            for mode in ("dense", "hybrid", "final")
        ],
    }

    if args.reranker_model:
        from sentence_transformers import CrossEncoder

        cross_encoder = CrossEncoder(args.reranker_model)

        def score(query: str, documents: Sequence[Document]) -> list[float]:
            pairs = [(query, document.page_content) for document in documents]
            return [float(value) for value in cross_encoder.predict(pairs)]

        reranker_label = args.reranker_model
    else:
        embeddings = load_embeddings()
        document_embeddings: dict[str, list[float]] = {}

        def score(query: str, documents: Sequence[Document]) -> list[float]:
            missing_documents = [
                document
                for document in documents
                if evidence_id(document) not in document_embeddings
            ]
            if missing_documents:
                vectors = embeddings.embed_documents(
                    [document.page_content for document in missing_documents]
                )
                document_embeddings.update(
                    {
                        evidence_id(document): vector
                        for document, vector in zip(
                            missing_documents, vectors, strict=True
                        )
                    }
                )
            query_vector = embeddings.embed_query(query)
            return [
                sum(
                    query_value * document_value
                    for query_value, document_value in zip(
                        query_vector,
                        document_embeddings[evidence_id(document)],
                        strict=True,
                    )
                )
                for document in documents
            ]

        reranker_label = "shared multilingual embedding cosine similarity"

    retrieval_modes = results["retrieval"]
    retrieval_modes.insert(
        2,
        evaluate_retrieval(cases, "hybrid_rerank", reranker=score),
    )
    results["reranker"] = reranker_label

    if args.answers:
        results["answers"] = evaluate_answers(cases, args.answer_limit)

    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
