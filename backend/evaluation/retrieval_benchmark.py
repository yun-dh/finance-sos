"""Offline evaluation for internal official-case retrieval only."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

from app.schemas import AnalyzeRequest
from app.services.llm_case_profile import merge_profiles
from app.services.retrieval import CaseRetriever, case_profile_for, load_case_records


DEFAULT_FIXTURE_PATH = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "retrieval_benchmark_100.json"
EXPECTED_GROUP_COUNTS = {
    "representative_fraud": 60,
    "hard_negative": 20,
    "normal_or_sparse": 15,
    "catalog_miss": 5,
}


class RetrievalBenchmarkValidationError(ValueError):
    """Raised when the retrieval benchmark fixture is malformed."""


def validate_retrieval_benchmark(document: dict[str, Any]) -> None:
    if not isinstance(document, dict) or not isinstance(document.get("version"), str):
        raise RetrievalBenchmarkValidationError("fixture must contain a version")
    scenarios = document.get("scenarios")
    if not isinstance(scenarios, list) or len(scenarios) != 100:
        raise RetrievalBenchmarkValidationError("fixture must contain exactly 100 scenarios")
    counts = Counter(item.get("group") for item in scenarios if isinstance(item, dict))
    if dict(counts) != EXPECTED_GROUP_COUNTS:
        raise RetrievalBenchmarkValidationError("fixture group distribution is invalid")

    active_case_ids = {case.case_id for case in load_case_records(require_profile=True)}
    seen_ids: set[str] = set()
    for item in scenarios:
        if not isinstance(item, dict):
            raise RetrievalBenchmarkValidationError("scenario must be an object")
        scenario_id = item.get("id")
        if not isinstance(scenario_id, str) or not scenario_id or scenario_id in seen_ids:
            raise RetrievalBenchmarkValidationError("scenario IDs must be unique non-empty strings")
        seen_ids.add(scenario_id)
        if not isinstance(item.get("description"), str) or not item["description"].strip():
            raise RetrievalBenchmarkValidationError(f"{scenario_id} needs a description")
        try:
            AnalyzeRequest.model_validate(item.get("request"))
        except Exception as exc:
            raise RetrievalBenchmarkValidationError(f"{scenario_id} has an invalid request: {exc}") from exc
        expected = item.get("retrieval_expectation")
        if not isinstance(expected, dict) or not isinstance(expected.get("expect_no_case"), bool):
            raise RetrievalBenchmarkValidationError(f"{scenario_id} has an invalid retrieval expectation")
        acceptable = expected.get("acceptable_case_ids", [])
        forbidden = expected.get("forbidden_case_ids", [])
        if not isinstance(acceptable, list) or not isinstance(forbidden, list):
            raise RetrievalBenchmarkValidationError(f"{scenario_id} case IDs must be lists")
        if any(not isinstance(case_id, str) for case_id in acceptable + forbidden):
            raise RetrievalBenchmarkValidationError(f"{scenario_id} case IDs must be strings")
        unknown = set(acceptable + forbidden).difference(active_case_ids)
        if unknown:
            raise RetrievalBenchmarkValidationError(f"{scenario_id} references unknown case IDs: {sorted(unknown)}")
        if expected["expect_no_case"] and acceptable:
            raise RetrievalBenchmarkValidationError(f"{scenario_id} cannot expect no case and allow a case")
        if item["group"] in {"normal_or_sparse", "catalog_miss"} and not expected["expect_no_case"]:
            raise RetrievalBenchmarkValidationError(f"{scenario_id} must expect no internal case")


def load_retrieval_benchmark(path: str | Path = DEFAULT_FIXTURE_PATH) -> dict[str, Any]:
    try:
        document = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RetrievalBenchmarkValidationError(f"could not load fixture: {exc}") from exc
    validate_retrieval_benchmark(document)
    return document


def evaluate_retrieval_scenario(
    scenario: dict[str, Any],
    *,
    retriever: CaseRetriever | None = None,
    profile_enricher: Any | None = None,
) -> dict[str, Any]:
    request = AnalyzeRequest.model_validate(scenario["request"])
    base_profile = case_profile_for(request)
    query_profile = (
        merge_profiles(base_profile, profile_enricher.enrich(request))
        if profile_enricher is not None
        else base_profile
    )
    results = (retriever or CaseRetriever()).search(request, top_k=3, query_profile=query_profile)
    actual_ids = [result.case_id for result in results]
    expected = scenario["retrieval_expectation"]
    acceptable = set(expected["acceptable_case_ids"])
    forbidden = set(expected["forbidden_case_ids"])
    no_case = expected["expect_no_case"]
    top1_hit = bool(actual_ids and actual_ids[0] in acceptable)
    top3_hit = bool(acceptable.intersection(actual_ids))
    forbidden_found = sorted(forbidden.intersection(actual_ids))
    passed = (not actual_ids if no_case else top3_hit) and not forbidden_found
    return {
        "id": scenario["id"],
        "group": scenario["group"],
        "profile_mode": "luna_enriched" if profile_enricher is not None else "rule_only",
        "actual_case_ids": actual_ids,
        "top1_hit": top1_hit,
        "top3_hit": top3_hit,
        "expect_no_case": no_case,
        "false_match": bool(no_case and actual_ids),
        "forbidden_case_ids": forbidden_found,
        "passed": passed,
    }


def aggregate_retrieval_metrics(results: list[dict[str, Any]]) -> dict[str, Any]:
    positive = [item for item in results if not item["expect_no_case"]]
    abstention = [item for item in results if item["expect_no_case"]]
    by_group: dict[str, dict[str, int]] = {}
    for group in EXPECTED_GROUP_COUNTS:
        group_results = [item for item in results if item["group"] == group]
        by_group[group] = {"total": len(group_results), "passed": sum(item["passed"] for item in group_results)}
    return {
        "total": len(results),
        "top1": {"numerator": sum(item["top1_hit"] for item in positive), "denominator": len(positive)},
        "top3": {"numerator": sum(item["top3_hit"] for item in positive), "denominator": len(positive)},
        "false_matches": sum(item["false_match"] for item in abstention),
        "forbidden_matches": sum(bool(item["forbidden_case_ids"]) for item in results),
        "groups": by_group,
    }


def evaluate_retrieval_benchmark(
    document: dict[str, Any], *, profile_enricher: Any | None = None
) -> dict[str, Any]:
    validate_retrieval_benchmark(document)
    retriever = CaseRetriever()
    results = [
        evaluate_retrieval_scenario(item, retriever=retriever, profile_enricher=profile_enricher)
        for item in document["scenarios"]
    ]
    return {
        "version": document["version"],
        "profile_mode": "luna_enriched" if profile_enricher is not None else "rule_only",
        "results": results,
        "metrics": aggregate_retrieval_metrics(results),
    }
