from __future__ import annotations

import json
from pathlib import Path

from app.schemas import AnalyzeRequest
from app.services.analysis import analyze_case
from app.services.retrieval import (
    KnowledgeRetriever,
    build_guidance_query,
    guidance_topics_for,
)


ROOT = Path(__file__).resolve().parents[1]
ANALYSIS_FIXTURE = ROOT / "tests" / "fixtures" / "analysis_benchmark_cases.json"
GUIDANCE_FIXTURE = ROOT / "tests" / "fixtures" / "guidance_retrieval_cases.json"


def percent(hits: int, total: int) -> str:
    return f"{(hits / total):.1%}" if total else "n/a"


def evaluate_analysis_path() -> dict[str, str | int]:
    cases = json.loads(ANALYSIS_FIXTURE.read_text(encoding="utf-8"))
    fraud_cases = [case for case in cases if case["kind"] == "fraud"]
    risk_hits = case_top1 = case_top3 = action_source_hits = 0
    normal_false_positives = 0

    for case in cases:
        result = analyze_case(AnalyzeRequest(**case["request"]))
        risk_hits += result.risk_level == case["expected_risk"]
        result_ids = [item.case_id for item in result.similar_cases]
        expected_case_ids = set(case["expected_case_ids"])
        if case["kind"] == "fraud":
            case_top1 += bool(result_ids and result_ids[0] in expected_case_ids)
            case_top3 += bool(expected_case_ids.intersection(result_ids[:3]))
        elif result.risk_level != "unclear" or result.similar_cases:
            normal_false_positives += 1

        returned_chunk_ids = {
            source.chunk_id for action in result.actions for source in action.sources
        }
        action_source_hits += bool(
            set(case["expected_action_chunk_ids"]).intersection(returned_chunk_ids)
        )

    return {
        "cases": len(cases),
        "fraud_cases": len(fraud_cases),
        "normal_cases": len(cases) - len(fraud_cases),
        "risk_accuracy": percent(risk_hits, len(cases)),
        "case_top1": percent(case_top1, len(fraud_cases)),
        "case_top3": percent(case_top3, len(fraud_cases)),
        "action_source_hit_rate": percent(action_source_hits, len(cases)),
        "normal_false_positives": normal_false_positives,
    }


def evaluate_guidance_queries() -> dict[str, str | int]:
    cases = json.loads(GUIDANCE_FIXTURE.read_text(encoding="utf-8"))
    retriever = KnowledgeRetriever(include_for_guidance=True)
    authored_top1 = authored_top3 = production_top1 = production_top3 = 0

    for case in cases:
        request = AnalyzeRequest(**case["request"])
        topics = guidance_topics_for(request)
        expected = set(case["expected_chunk_ids"])
        authored = retriever.search(
            case["query"], top_k=3, topics=topics, situation=request.situation
        )
        production = retriever.search(
            build_guidance_query(request),
            top_k=3,
            topics=topics,
            situation=request.situation,
        )
        authored_ids = [result.chunk_id for result in authored]
        production_ids = [result.chunk_id for result in production]
        authored_top1 += bool(authored_ids and authored_ids[0] in expected)
        authored_top3 += bool(expected.intersection(authored_ids))
        production_top1 += bool(production_ids and production_ids[0] in expected)
        production_top3 += bool(expected.intersection(production_ids))

    return {
        "cases": len(cases),
        "fixture_authored_top1": percent(authored_top1, len(cases)),
        "fixture_authored_top3": percent(authored_top3, len(cases)),
        "raw_production_query_top1": percent(production_top1, len(cases)),
        "raw_production_query_top3": percent(production_top3, len(cases)),
        "note": "raw query is diagnostic; user-facing accuracy is measured by analysis action_source_hit_rate",
    }


if __name__ == "__main__":
    print(
        json.dumps(
            {
                "production_analysis_path": evaluate_analysis_path(),
                "guidance_query_diagnostic": evaluate_guidance_queries(),
            },
            ensure_ascii=False,
            indent=2,
        )
    )
