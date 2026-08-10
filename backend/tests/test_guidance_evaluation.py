import json
from pathlib import Path

from app.schemas import AnalyzeRequest
from app.services.retrieval import (
    KnowledgeRetriever,
    build_guidance_query,
    guidance_topics_for,
)


FIXTURE_PATH = Path(__file__).parent / "fixtures" / "guidance_retrieval_cases.json"


def load_cases() -> list[dict]:
    return json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))


def test_guidance_evaluation_fixture_has_thirty_cases() -> None:
    cases = load_cases()

    assert len(cases) == 30
    assert len({case["case_id"] for case in cases}) == 30
    assert all(case["expected_topics"] for case in cases)
    assert all(case["expected_chunk_ids"] for case in cases)
    assert all("forbidden_top_topics" in case for case in cases)
    assert all(isinstance(case["safety_critical"], bool) for case in cases)


def test_guidance_retrieval_meets_quality_gates() -> None:
    cases = load_cases()
    retriever = KnowledgeRetriever(include_for_guidance=True)
    top1_hits = 0
    top3_hits = 0
    safety_mismatches: list[str] = []

    for case in cases:
        request = AnalyzeRequest(**case["request"])
        topics = guidance_topics_for(request)
        assert set(case["expected_topics"]).issubset(topics), case["case_id"]
        results = retriever.search(
            case["query"],
            top_k=3,
            topics=topics,
            situation=request.situation,
        )
        result_ids = [result.chunk_id for result in results]
        expected = set(case["expected_chunk_ids"])
        top1_hits += bool(result_ids and result_ids[0] in expected)
        top3_hits += bool(expected & set(result_ids))
        if case["safety_critical"] and results:
            forbidden = set(case["forbidden_top_topics"])
            if forbidden & set(results[0].action_topics):
                safety_mismatches.append(case["case_id"])

    assert top1_hits / len(cases) >= 0.80, f"Top-1: {top1_hits}/{len(cases)}"
    assert top3_hits / len(cases) >= 0.90, f"Top-3: {top3_hits}/{len(cases)}"
    assert safety_mismatches == []


def test_production_guidance_queries_meet_quality_gates() -> None:
    """Measure the query path used by AnalyzeRequest, not fixture-authored queries."""
    cases = load_cases()
    retriever = KnowledgeRetriever(include_for_guidance=True)
    top1_hits = 0
    top3_hits = 0
    safety_mismatches: list[str] = []

    for case in cases:
        request = AnalyzeRequest(**case["request"])
        topics = guidance_topics_for(request)
        results = retriever.search(
            build_guidance_query(request),
            top_k=3,
            topics=topics,
            situation=request.situation,
        )
        result_ids = [result.chunk_id for result in results]
        expected = set(case["expected_chunk_ids"])
        top1_hits += bool(result_ids and result_ids[0] in expected)
        top3_hits += bool(expected & set(result_ids))
        if case["safety_critical"] and results:
            forbidden = set(case["forbidden_top_topics"])
            if forbidden & set(results[0].action_topics):
                safety_mismatches.append(case["case_id"])

    assert top1_hits / len(cases) >= 0.80, (
        f"production-query Top-1: {top1_hits}/{len(cases)}"
    )
    assert top3_hits / len(cases) >= 0.90, (
        f"production-query Top-3: {top3_hits}/{len(cases)}"
    )
    assert safety_mismatches == []
