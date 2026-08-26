import json
from pathlib import Path

from app.schemas import AnalyzeRequest
from app.services.analysis import analyze_case


FIXTURE_PATH = Path(__file__).parent / "fixtures" / "analysis_benchmark_cases.json"


def load_cases() -> list[dict]:
    return json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))


def test_analysis_benchmark_covers_fraud_and_normal_inputs() -> None:
    cases = load_cases()

    assert len(cases) >= 16
    assert len({case["case_id"] for case in cases}) == len(cases)
    assert sum(case["kind"] == "fraud" for case in cases) >= 12
    assert sum(case["kind"] == "normal" for case in cases) >= 3


def test_production_analysis_path_meets_quality_gates() -> None:
    cases = load_cases()
    fraud_cases = [case for case in cases if case["kind"] == "fraud"]
    risk_hits = 0
    top1_hits = 0
    top3_hits = 0
    action_topic_hits = 0
    action_source_hits = 0
    normal_false_positives: list[str] = []

    for case in cases:
        result = analyze_case(AnalyzeRequest(**case["request"]))
        risk_hits += result.risk_level == case["expected_risk"]
        result_ids = [item.case_id for item in result.similar_cases]
        expected_case_ids = set(case["expected_case_ids"])

        if case["kind"] == "fraud":
            top1_hits += bool(result_ids and result_ids[0] in expected_case_ids)
            top3_hits += bool(expected_case_ids.intersection(result_ids[:3]))
        elif result.risk_level != "unclear" or result.similar_cases:
            normal_false_positives.append(case["case_id"])

        returned_topics = {
            topic
            for action in result.actions
            for source in action.sources
            for topic in source.action_topics
        }
        returned_chunk_ids = {
            source.chunk_id for action in result.actions for source in action.sources
        }
        action_topic_hits += set(case["expected_action_topics"]).issubset(returned_topics)
        action_source_hits += bool(
            set(case["expected_action_chunk_ids"]).intersection(returned_chunk_ids)
        )

    assert risk_hits / len(cases) >= 0.95, f"risk: {risk_hits}/{len(cases)}"
    assert top1_hits / len(fraud_cases) >= 0.80, f"case Top-1: {top1_hits}/{len(fraud_cases)}"
    assert top3_hits / len(fraud_cases) >= 0.90, f"case Top-3: {top3_hits}/{len(fraud_cases)}"
    assert action_topic_hits / len(cases) >= 0.90, f"action topics: {action_topic_hits}/{len(cases)}"
    assert action_source_hits / len(cases) >= 0.90, f"action sources: {action_source_hits}/{len(cases)}"
    assert normal_false_positives == []
