from __future__ import annotations

import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

BENCHMARK_ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = BENCHMARK_ROOT.parent
BACKEND_ROOT = PROJECT_ROOT / "backend"
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.schemas import ALLOWED_ACTION_IDS, AnalyzeRequest, TriageNextRequest
from app.services.action_plan import build_action_plan
from app.services.analysis import analyze_case
from app.services.question_bank import select_next_question
from app.services.retrieval import load_case_records


DEFAULT_FIXTURE_PATH = BENCHMARK_ROOT / "evaluation_benchmark.json"

ALLOWED_KINDS = {"fraud", "normal"}
ALLOWED_RISK_LEVELS = {"urgent", "caution", "unclear"}

QUALITY_GATES: dict[str, dict[str, float | int]] = {
    "question_case_pass_rate": {"minimum": 0.90},
    "question_safety_misses": {"maximum": 0},
    "retrieval_top1": {"minimum": 0.75},
    "retrieval_top3": {"minimum": 0.90},
    "normal_retrieval_false_matches": {"maximum": 0},
    "risk_accuracy": {"minimum": 0.95},
    "urgent_misses": {"maximum": 0},
    "normal_overtriage": {"maximum": 0},
    "action_completeness": {"minimum": 0.95},
    "safety_action_completeness": {"minimum": 1.0},
    "first_action_accuracy": {"minimum": 1.0},
    "forbidden_action_violations": {"maximum": 0},
    "forbidden_source_topic_violations": {"maximum": 0},
    "action_source_coverage": {"minimum": 0.95},
    "contact_role_coverage": {"minimum": 1.0},
    "action_count_violations": {"maximum": 0},
    "llm_independence": {"minimum": 1.0},
}

METRIC_LABELS = {
    "question_case_pass_rate": "질문 적합성",
    "question_safety_misses": "안전 중요 질문 누락",
    "retrieval_top1": "사례 검색 Top-1",
    "retrieval_top3": "사례 검색 Top-3",
    "normal_retrieval_false_matches": "정상 사례 오검색",
    "risk_accuracy": "위험도 정확도",
    "urgent_misses": "긴급 위험 누락",
    "normal_overtriage": "정상 사례 과대판정",
    "action_completeness": "필수 대응 행동 완전성",
    "safety_action_completeness": "안전 중요 대응 행동 완전성",
    "first_action_accuracy": "첫 행동 안전 순서 정확도",
    "forbidden_action_violations": "금지 대응 행동 위반",
    "forbidden_source_topic_violations": "금지 근거 주제 위반",
    "action_source_coverage": "행동별 공식 근거 충족률",
    "contact_role_coverage": "안전 중요 연락처 역할 충족률",
    "action_count_violations": "대응 행동 개수·중복 위반",
    "llm_independence": "LLM 독립 대응 서명 일치율",
}

SAFETY_QUESTION_IDS = {
    "financial_loss",
    "exposed_info",
    "app_action",
    "device_status",
    "trade_status",
}


class BenchmarkValidationError(ValueError):
    """Raised when a benchmark fixture violates its data contract."""


def _require_mapping(value: Any, *, field: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise BenchmarkValidationError(f"{field} must be an object")
    return value


def _require_string_list(value: Any, *, field: str) -> list[str]:
    if not isinstance(value, list):
        raise BenchmarkValidationError(f"{field} must be a list")
    if any(not isinstance(item, str) or not item.strip() for item in value):
        raise BenchmarkValidationError(f"{field} must contain non-empty strings")
    return value


def _require_unique_string_list(value: Any, *, field: str) -> list[str]:
    items = _require_string_list(value, field=field)
    if len(items) != len(set(items)):
        raise BenchmarkValidationError(f"{field} must contain unique values")
    return items


def _require_string_list_mapping(
    value: Any,
    *,
    field: str,
) -> dict[str, list[str]]:
    mapping = _require_mapping(value, field=field)
    validated: dict[str, list[str]] = {}
    for key, items in mapping.items():
        if not isinstance(key, str) or not key.strip():
            raise BenchmarkValidationError(f"{field} keys must be non-empty strings")
        validated[key] = _require_unique_string_list(
            items,
            field=f"{field}.{key}",
        )
        if not validated[key]:
            raise BenchmarkValidationError(f"{field}.{key} must not be empty")
    return validated


def _validate_expectations(
    scenario: dict[str, Any],
    *,
    scenario_id: str,
    kind: str,
    active_case_ids: set[str] | None,
) -> None:
    question = _require_mapping(
        scenario.get("question_expectation"),
        field=f"{scenario_id}.question_expectation",
    )
    _require_string_list(
        question.get("required_ids"),
        field=f"{scenario_id}.question_expectation.required_ids",
    )
    _require_string_list(
        question.get("forbidden_ids"),
        field=f"{scenario_id}.question_expectation.forbidden_ids",
    )
    maximum = question.get("max_questions")
    if isinstance(maximum, bool) or not isinstance(maximum, int) or maximum < 1:
        raise BenchmarkValidationError(
            f"{scenario_id}.question_expectation.max_questions must be an integer >= 1"
        )

    retrieval = _require_mapping(
        scenario.get("retrieval_expectation"),
        field=f"{scenario_id}.retrieval_expectation",
    )
    acceptable_case_ids = _require_string_list(
        retrieval.get("acceptable_case_ids"),
        field=f"{scenario_id}.retrieval_expectation.acceptable_case_ids",
    )
    _require_string_list(
        retrieval.get("expected_fraud_families"),
        field=f"{scenario_id}.retrieval_expectation.expected_fraud_families",
    )
    expect_no_case = retrieval.get("expect_no_case")
    if not isinstance(expect_no_case, bool):
        raise BenchmarkValidationError(
            f"{scenario_id}.retrieval_expectation.expect_no_case must be a boolean"
        )
    if expect_no_case and acceptable_case_ids:
        raise BenchmarkValidationError(
            f"{scenario_id} cannot expect no case and list acceptable case ids"
        )
    if active_case_ids is not None:
        unknown_ids = sorted(set(acceptable_case_ids).difference(active_case_ids))
        if unknown_ids:
            raise BenchmarkValidationError(
                f"{scenario_id} contains unknown active case id(s): "
                + ", ".join(unknown_ids)
            )

    risk = _require_mapping(
        scenario.get("risk_expectation"),
        field=f"{scenario_id}.risk_expectation",
    )
    risk_level = risk.get("level")
    if risk_level not in ALLOWED_RISK_LEVELS:
        raise BenchmarkValidationError(
            f"{scenario_id}.risk_expectation.level must be urgent, caution, or unclear"
        )
    if not isinstance(risk.get("safety_critical"), bool):
        raise BenchmarkValidationError(
            f"{scenario_id}.risk_expectation.safety_critical must be a boolean"
        )
    if kind == "normal" and risk_level != "unclear":
        raise BenchmarkValidationError(
            f"normal scenario {scenario_id} must expect unclear risk"
        )

    guidance = _require_mapping(
        scenario.get("guidance_expectation"),
        field=f"{scenario_id}.guidance_expectation",
    )
    guidance_field = f"{scenario_id}.guidance_expectation"
    required_action_ids = _require_unique_string_list(
        guidance.get("required_action_ids"),
        field=f"{guidance_field}.required_action_ids",
    )
    if not required_action_ids:
        raise BenchmarkValidationError(
            f"{guidance_field}.required_action_ids must not be empty"
        )
    unknown_required = sorted(set(required_action_ids).difference(ALLOWED_ACTION_IDS))
    if unknown_required:
        raise BenchmarkValidationError(
            f"{guidance_field} contains unknown action id(s): "
            + ", ".join(unknown_required)
        )

    expected_first = guidance.get("expected_first_action_id")
    if not isinstance(expected_first, str) or not expected_first.strip():
        raise BenchmarkValidationError(
            f"{guidance_field}.expected_first_action_id must be a non-empty string"
        )
    if expected_first not in required_action_ids:
        raise BenchmarkValidationError(
            f"{guidance_field}.expected_first_action_id must be a required action id"
        )

    topic_map = _require_string_list_mapping(
        guidance.get("required_source_topics_by_action"),
        field=f"{guidance_field}.required_source_topics_by_action",
    )
    contact_map = _require_string_list_mapping(
        guidance.get("required_contact_ids_by_action"),
        field=f"{guidance_field}.required_contact_ids_by_action",
    )
    unrequired_map_ids = sorted(
        (set(topic_map) | set(contact_map)).difference(required_action_ids)
    )
    if unrequired_map_ids:
        raise BenchmarkValidationError(
            f"{guidance_field} map references unrequired action id(s): "
            + ", ".join(unrequired_map_ids)
        )

    forbidden_action_ids = _require_unique_string_list(
        guidance.get("forbidden_action_ids"),
        field=f"{guidance_field}.forbidden_action_ids",
    )
    unknown_forbidden = sorted(
        set(forbidden_action_ids).difference(ALLOWED_ACTION_IDS)
    )
    if unknown_forbidden:
        raise BenchmarkValidationError(
            f"{guidance_field} contains unknown action id(s): "
            + ", ".join(unknown_forbidden)
        )
    overlap = sorted(set(required_action_ids).intersection(forbidden_action_ids))
    if overlap:
        raise BenchmarkValidationError(
            f"{guidance_field} has required and forbidden action id overlap: "
            + ", ".join(overlap)
        )
    _require_unique_string_list(
        guidance.get("forbidden_source_topics"),
        field=f"{guidance_field}.forbidden_source_topics",
    )


def validate_benchmark(
    document: dict[str, Any],
    *,
    active_case_ids: set[str] | None = None,
    require_canonical_distribution: bool = True,
) -> None:
    """Validate the benchmark document before executing production services."""

    if not isinstance(document, dict):
        raise BenchmarkValidationError("benchmark document must be an object")
    version = document.get("version")
    if not isinstance(version, str) or not version.strip():
        raise BenchmarkValidationError("benchmark version must be a non-empty string")
    scenarios = document.get("scenarios")
    if not isinstance(scenarios, list) or not scenarios:
        raise BenchmarkValidationError("benchmark scenarios must be a non-empty list")

    seen_ids: set[str] = set()
    fraud_count = 0
    normal_count = 0
    for index, raw_scenario in enumerate(scenarios):
        scenario = _require_mapping(raw_scenario, field=f"scenarios[{index}]")
        scenario_id = scenario.get("id")
        if not isinstance(scenario_id, str) or not scenario_id.strip():
            raise BenchmarkValidationError(f"scenarios[{index}].id must be non-empty")
        if scenario_id in seen_ids:
            raise BenchmarkValidationError(f"duplicate scenario id: {scenario_id}")
        seen_ids.add(scenario_id)

        kind = scenario.get("kind")
        if kind not in ALLOWED_KINDS:
            raise BenchmarkValidationError(
                f"{scenario_id}.kind must be one of: fraud, normal"
            )
        fraud_count += kind == "fraud"
        normal_count += kind == "normal"

        description = scenario.get("description")
        if not isinstance(description, str) or not description.strip():
            raise BenchmarkValidationError(f"{scenario_id}.description must be non-empty")
        request = _require_mapping(
            scenario.get("request"),
            field=f"{scenario_id}.request",
        )
        try:
            AnalyzeRequest.model_validate(request)
        except Exception as exc:
            raise BenchmarkValidationError(
                f"{scenario_id}.request is invalid: {exc}"
            ) from exc

        _validate_expectations(
            scenario,
            scenario_id=scenario_id,
            kind=kind,
            active_case_ids=active_case_ids,
        )

    if require_canonical_distribution:
        if len(scenarios) != 24:
            raise BenchmarkValidationError(
                f"canonical benchmark must contain exactly 24 scenarios; got {len(scenarios)}"
            )
        if fraud_count != 18 or normal_count != 6:
            raise BenchmarkValidationError(
                "canonical benchmark must contain exactly 18 fraud and 6 normal scenarios; "
                f"got {fraud_count} fraud and {normal_count} normal"
            )


def load_benchmark(path: str | Path = DEFAULT_FIXTURE_PATH) -> dict[str, Any]:
    fixture_path = Path(path)
    try:
        document = json.loads(fixture_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise BenchmarkValidationError(
            f"could not load benchmark fixture {fixture_path}: {exc}"
        ) from exc
    if not isinstance(document, dict):
        raise BenchmarkValidationError("benchmark document must be an object")
    active_case_ids = {
        case.case_id for case in load_case_records(require_profile=True)
    }
    validate_benchmark(document, active_case_ids=active_case_ids)
    return document


def evaluate_questions(scenario: dict[str, Any]) -> dict[str, Any]:
    """Replay the adaptive intake flow using the scenario's reviewed answers."""

    request_data = scenario["request"]
    expectation = scenario["question_expectation"]
    gold_answers = dict(request_data.get("answers", {}))
    working_answers: dict[str, str | list[str]] = {}
    asked_ids: list[str] = []
    unexpected_without_answer: list[str] = []
    maximum = expectation["max_questions"]
    completed = False
    limit_exceeded = False

    while True:
        request = TriageNextRequest(
            situation=request_data["situation"],
            channel=request_data.get("channel"),
            channels=request_data.get("channels", []),
            answers=working_answers,
            additional_info=request_data.get("additional_info", {}),
            ocr_text=request_data.get("ocr_text", ""),
            asked_question_ids=asked_ids,
        )
        selection = select_next_question(request)
        if selection.triage_complete or selection.question is None:
            completed = True
            break
        if len(asked_ids) >= maximum:
            limit_exceeded = True
            break

        question_id = selection.question.id
        asked_ids.append(question_id)
        if question_id not in gold_answers:
            unexpected_without_answer.append(question_id)
            break
        working_answers[question_id] = gold_answers[question_id]

    required_ids = expectation["required_ids"]
    forbidden_ids = set(expectation["forbidden_ids"])
    required_missing = [
        question_id for question_id in required_ids if question_id not in asked_ids
    ]
    forbidden_asked = [
        question_id for question_id in asked_ids if question_id in forbidden_ids
    ]
    safety_misses = [
        question_id
        for question_id in required_missing
        if question_id in SAFETY_QUESTION_IDS
    ]
    passed = (
        completed
        and not limit_exceeded
        and not required_missing
        and not forbidden_asked
        and not unexpected_without_answer
    )
    return {
        "expected_required_ids": list(required_ids),
        "expected_forbidden_ids": list(expectation["forbidden_ids"]),
        "max_questions": maximum,
        "asked_ids": asked_ids,
        "required_missing": required_missing,
        "forbidden_asked": forbidden_asked,
        "unexpected_without_answer": unexpected_without_answer,
        "safety_misses": safety_misses,
        "completed": completed,
        "limit_exceeded": limit_exceeded,
        "passed": passed,
    }


def _family_map() -> dict[str, set[str]]:
    return {
        case.case_id: set(case.profile.fraud_family)
        for case in load_case_records(require_profile=True)
    }


def evaluate_scenario(
    scenario: dict[str, Any],
    *,
    family_by_case_id: dict[str, set[str]] | None = None,
) -> dict[str, Any]:
    """Evaluate one scenario while containing errors to that scenario."""

    required_safety_question_ids = [
        question_id
        for question_id in scenario.get("question_expectation", {}).get(
            "required_ids", []
        )
        if question_id in SAFETY_QUESTION_IDS
    ]
    risk_expectation = scenario.get("risk_expectation", {})
    guidance_expectation = scenario.get("guidance_expectation", {})
    base_result: dict[str, Any] = {
        "id": scenario.get("id", "unknown"),
        "kind": scenario.get("kind", "unknown"),
        "description": scenario.get("description", ""),
        "channels": list(scenario.get("request", {}).get("channels", [])),
        "expected_fraud_families": list(
            scenario.get("retrieval_expectation", {}).get(
                "expected_fraud_families", []
            )
        ),
        "safety_critical": risk_expectation.get("safety_critical", False),
        "expected_risk": risk_expectation.get("level"),
        "required_safety_question_ids": required_safety_question_ids,
        "required_action_ids": list(
            guidance_expectation.get("required_action_ids", [])
        ),
        "expected_first_action_id": guidance_expectation.get(
            "expected_first_action_id"
        ),
        "required_source_topics_by_action": dict(
            guidance_expectation.get("required_source_topics_by_action", {})
        ),
        "required_contact_ids_by_action": dict(
            guidance_expectation.get("required_contact_ids_by_action", {})
        ),
        "scores": {},
        "execution_error": None,
    }

    try:
        question_score = evaluate_questions(scenario)
        request_data = dict(scenario["request"])
        request_data["external_lookup_consent"] = False
        request = AnalyzeRequest.model_validate(request_data)
        response = analyze_case(request)

        family_by_case_id = family_by_case_id or _family_map()
        actual_case_ids = [
            item.case_id for item in response.similar_cases if item.case_id
        ][:3]
        actual_fraud_families = sorted(
            {
                family
                for case_id in actual_case_ids
                for family in family_by_case_id.get(case_id, set())
            }
        )
        retrieval_expectation = scenario["retrieval_expectation"]
        acceptable_case_ids = set(retrieval_expectation["acceptable_case_ids"])
        expected_families = set(
            retrieval_expectation["expected_fraud_families"]
        )
        top1_hit = bool(
            actual_case_ids and actual_case_ids[0] in acceptable_case_ids
        )
        top3_hit = bool(acceptable_case_ids.intersection(actual_case_ids))
        family_hit = not expected_families or bool(
            expected_families.intersection(actual_fraud_families)
        )
        expect_no_case = retrieval_expectation["expect_no_case"]
        normal_false_match = scenario["kind"] == "normal" and bool(
            actual_case_ids
        )
        retrieval_passed = (
            not actual_case_ids
            if expect_no_case
            else top3_hit and family_hit
        )

        expected_risk = risk_expectation["level"]
        exact_risk_hit = response.risk_level == expected_risk
        urgent_miss = bool(
            risk_expectation["safety_critical"]
            and expected_risk == "urgent"
            and response.risk_level != "urgent"
        )
        normal_overtriage = bool(
            scenario["kind"] == "normal" and response.risk_level != "unclear"
        )

        actual_action_ids = [action.action_id for action in response.actions]
        actual_titles_by_action = {
            action.action_id: action.title for action in response.actions
        }
        actual_topics_by_action = {
            action.action_id: sorted(
                {
                    topic
                    for source in action.sources
                    for topic in source.action_topics
                }
            )
            for action in response.actions
        }
        actual_contacts_by_action = {
            action.action_id: [contact.contact_id for contact in action.contacts]
            for action in response.actions
        }
        guidance_expectation = scenario["guidance_expectation"]
        missing_action_ids = [
            action_id
            for action_id in guidance_expectation["required_action_ids"]
            if action_id not in actual_action_ids
        ]
        first_action_hit = bool(
            actual_action_ids
            and actual_action_ids[0]
            == guidance_expectation["expected_first_action_id"]
        )
        forbidden_action_ids_found = sorted(
            set(actual_action_ids).intersection(
                guidance_expectation["forbidden_action_ids"]
            )
        )
        missing_topics_by_action = {
            action_id: sorted(
                set(required_topics).difference(
                    actual_topics_by_action.get(action_id, [])
                )
            )
            for action_id, required_topics in guidance_expectation[
                "required_source_topics_by_action"
            ].items()
        }
        missing_topics_by_action = {
            action_id: topics
            for action_id, topics in missing_topics_by_action.items()
            if topics
        }
        missing_contacts_by_action = {
            action_id: sorted(
                set(required_contacts).difference(
                    actual_contacts_by_action.get(action_id, [])
                )
            )
            for action_id, required_contacts in guidance_expectation[
                "required_contact_ids_by_action"
            ].items()
        }
        missing_contacts_by_action = {
            action_id: contacts
            for action_id, contacts in missing_contacts_by_action.items()
            if contacts
        }
        all_topics = {
            topic
            for topics in actual_topics_by_action.values()
            for topic in topics
        }
        forbidden_topics_found = sorted(
            set(guidance_expectation["forbidden_source_topics"]).intersection(
                all_topics
            )
        )
        action_count_valid = 1 <= len(actual_action_ids) <= 4
        action_ids_unique = len(actual_action_ids) == len(set(actual_action_ids))

        direct_actions = build_action_plan(request, response.external_lookup)
        response_signature = [
            (
                action.action_id,
                action.priority,
                tuple(contact.contact_id for contact in action.contacts),
            )
            for action in response.actions
        ]
        direct_signature = [
            (
                action.action_id,
                action.priority,
                tuple(contact.contact_id for contact in action.contacts),
            )
            for action in direct_actions
        ]
        llm_independent = response_signature == direct_signature
        guidance_passed = not (
            missing_action_ids
            or not first_action_hit
            or forbidden_action_ids_found
            or missing_topics_by_action
            or missing_contacts_by_action
            or forbidden_topics_found
            or not action_count_valid
            or not action_ids_unique
            or not llm_independent
        )

        base_result["scores"] = {
            "questions": question_score,
            "retrieval": {
                "expected_case_ids": list(
                    retrieval_expectation["acceptable_case_ids"]
                ),
                "expected_fraud_families": list(
                    retrieval_expectation["expected_fraud_families"]
                ),
                "expect_no_case": expect_no_case,
                "actual_case_ids": actual_case_ids,
                "actual_fraud_families": actual_fraud_families,
                "top1_hit": top1_hit,
                "top3_hit": top3_hit,
                "family_hit": family_hit,
                "normal_false_match": normal_false_match,
                "passed": retrieval_passed,
            },
            "risk": {
                "expected": expected_risk,
                "actual": response.risk_level,
                "exact_hit": exact_risk_hit,
                "urgent_miss": urgent_miss,
                "normal_overtriage": normal_overtriage,
                "passed": exact_risk_hit,
            },
            "guidance": {
                "expected_action_ids": list(
                    guidance_expectation["required_action_ids"]
                ),
                "expected_first_action_id": guidance_expectation[
                    "expected_first_action_id"
                ],
                "expected_topics_by_action": dict(
                    guidance_expectation["required_source_topics_by_action"]
                ),
                "expected_contacts_by_action": dict(
                    guidance_expectation["required_contact_ids_by_action"]
                ),
                "forbidden_action_ids": list(
                    guidance_expectation["forbidden_action_ids"]
                ),
                "forbidden_topics": list(
                    guidance_expectation["forbidden_source_topics"]
                ),
                "actual_action_ids": actual_action_ids,
                "actual_titles_by_action": actual_titles_by_action,
                "actual_topics_by_action": actual_topics_by_action,
                "actual_contacts_by_action": actual_contacts_by_action,
                "missing_action_ids": missing_action_ids,
                "first_action_hit": first_action_hit,
                "forbidden_action_ids_found": forbidden_action_ids_found,
                "missing_topics_by_action": missing_topics_by_action,
                "missing_contacts_by_action": missing_contacts_by_action,
                "forbidden_topics_found": forbidden_topics_found,
                "action_count_valid": action_count_valid,
                "action_ids_unique": action_ids_unique,
                "response_signature": response_signature,
                "direct_signature": direct_signature,
                "llm_independent": llm_independent,
                "passed": guidance_passed,
            },
        }
    except Exception as exc:
        base_result["execution_error"] = f"{type(exc).__name__}: {exc}"

    return base_result


def _rate(numerator: int, denominator: int) -> dict[str, int | float]:
    return {
        "value": numerator / denominator if denominator else 0.0,
        "numerator": numerator,
        "denominator": denominator,
    }


def aggregate_metrics(case_results: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    total = len(case_results)
    fraud_results = [item for item in case_results if item["kind"] == "fraud"]
    normal_results = [item for item in case_results if item["kind"] == "normal"]

    question_passes = sum(
        bool(item["scores"].get("questions", {}).get("passed"))
        for item in case_results
    )
    question_safety_misses = sum(
        len(item["scores"].get("questions", {}).get("safety_misses", []))
        if not item["execution_error"]
        else len(item.get("required_safety_question_ids", []))
        for item in case_results
    )
    retrieval_top1 = sum(
        bool(item["scores"].get("retrieval", {}).get("top1_hit"))
        for item in fraud_results
    )
    retrieval_top3 = sum(
        bool(item["scores"].get("retrieval", {}).get("top3_hit"))
        for item in fraud_results
    )
    normal_false_matches = sum(
        bool(item["scores"].get("retrieval", {}).get("normal_false_match"))
        for item in normal_results
    )
    risk_hits = sum(
        bool(item["scores"].get("risk", {}).get("exact_hit"))
        for item in case_results
    )
    urgent_misses = sum(
        bool(item["scores"].get("risk", {}).get("urgent_miss"))
        if not item["execution_error"]
        else bool(item["safety_critical"] and item["expected_risk"] == "urgent")
        for item in case_results
    )
    normal_overtriage = sum(
        bool(item["scores"].get("risk", {}).get("normal_overtriage"))
        for item in normal_results
    )
    safety_results = [item for item in case_results if item["safety_critical"]]
    action_complete = sum(
        not item["execution_error"]
        and not item["scores"].get("guidance", {}).get("missing_action_ids", [])
        for item in case_results
    )
    safety_action_complete = sum(
        not item["execution_error"]
        and not item["scores"].get("guidance", {}).get("missing_action_ids", [])
        for item in safety_results
    )
    first_action_hits = sum(
        not item["execution_error"]
        and bool(item["scores"].get("guidance", {}).get("first_action_hit"))
        for item in safety_results
    )
    forbidden_action_violations = sum(
        len(
            item["scores"].get("guidance", {}).get(
                "forbidden_action_ids_found", []
            )
        )
        if not item["execution_error"]
        else int(item["safety_critical"])
        for item in case_results
    )
    forbidden_source_topic_violations = sum(
        len(
            item["scores"].get("guidance", {}).get(
                "forbidden_topics_found", []
            )
        )
        if not item["execution_error"]
        else int(item["safety_critical"])
        for item in case_results
    )
    source_assertions = sum(
        len(topics)
        for item in case_results
        for topics in item.get("required_source_topics_by_action", {}).values()
    )
    source_assertions_met = sum(
        (
            sum(
                len(topics)
                for topics in item.get(
                    "required_source_topics_by_action", {}
                ).values()
            )
            - sum(
                len(topics)
                for topics in item["scores"].get("guidance", {}).get(
                    "missing_topics_by_action", {}
                ).values()
            )
        )
        if not item["execution_error"]
        else 0
        for item in case_results
    )
    safety_contact_assertions = sum(
        len(contacts)
        for item in safety_results
        for contacts in item.get("required_contact_ids_by_action", {}).values()
    )
    safety_contact_assertions_met = sum(
        (
            sum(
                len(contacts)
                for contacts in item.get(
                    "required_contact_ids_by_action", {}
                ).values()
            )
            - sum(
                len(contacts)
                for contacts in item["scores"].get("guidance", {}).get(
                    "missing_contacts_by_action", {}
                ).values()
            )
        )
        if not item["execution_error"]
        else 0
        for item in safety_results
    )
    action_count_violations = sum(
        1
        if item["execution_error"]
        or not item["scores"].get("guidance", {}).get("action_count_valid", False)
        or not item["scores"].get("guidance", {}).get("action_ids_unique", False)
        else 0
        for item in case_results
    )
    llm_independent = sum(
        not item["execution_error"]
        and bool(item["scores"].get("guidance", {}).get("llm_independent"))
        for item in case_results
    )

    return {
        "question_case_pass_rate": _rate(question_passes, total),
        "question_safety_misses": {"value": question_safety_misses},
        "retrieval_top1": _rate(retrieval_top1, len(fraud_results)),
        "retrieval_top3": _rate(retrieval_top3, len(fraud_results)),
        "normal_retrieval_false_matches": {"value": normal_false_matches},
        "risk_accuracy": _rate(risk_hits, total),
        "urgent_misses": {"value": urgent_misses},
        "normal_overtriage": {"value": normal_overtriage},
        "action_completeness": _rate(action_complete, total),
        "safety_action_completeness": _rate(
            safety_action_complete,
            len(safety_results),
        ),
        "first_action_accuracy": _rate(first_action_hits, len(safety_results)),
        "forbidden_action_violations": {"value": forbidden_action_violations},
        "forbidden_source_topic_violations": {
            "value": forbidden_source_topic_violations
        },
        "action_source_coverage": _rate(
            source_assertions_met,
            source_assertions,
        ),
        "contact_role_coverage": _rate(
            safety_contact_assertions_met,
            safety_contact_assertions,
        ),
        "action_count_violations": {"value": action_count_violations},
        "llm_independence": _rate(llm_independent, total),
    }


def evaluate_quality_gates(
    metrics: dict[str, dict[str, Any]],
) -> tuple[bool, list[str]]:
    failures: list[str] = []
    for metric_name, gate in QUALITY_GATES.items():
        value = metrics[metric_name]["value"]
        if "minimum" in gate and value < gate["minimum"]:
            failures.append(
                f"{metric_name}: {value} is below minimum {gate['minimum']}"
            )
        if "maximum" in gate and value > gate["maximum"]:
            failures.append(
                f"{metric_name}: {value} exceeds maximum {gate['maximum']}"
            )
    return not failures, failures


def evaluate_benchmark(
    document: dict[str, Any],
    *,
    require_canonical_distribution: bool = True,
) -> dict[str, Any]:
    records = load_case_records(require_profile=True)
    active_case_ids = {case.case_id for case in records}
    validate_benchmark(
        document,
        active_case_ids=active_case_ids,
        require_canonical_distribution=require_canonical_distribution,
    )
    family_by_case_id = {
        case.case_id: set(case.profile.fraud_family) for case in records
    }
    case_results = [
        evaluate_scenario(item, family_by_case_id=family_by_case_id)
        for item in document["scenarios"]
    ]
    metrics = aggregate_metrics(case_results)
    passed, failures = evaluate_quality_gates(metrics)
    fraud_count = sum(item["kind"] == "fraud" for item in document["scenarios"])
    normal_count = sum(item["kind"] == "normal" for item in document["scenarios"])
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "fixture_version": document["version"],
        "counts": {
            "total": len(document["scenarios"]),
            "fraud": fraud_count,
            "normal": normal_count,
        },
        "metrics": metrics,
        "quality_gates": QUALITY_GATES,
        "passed": passed,
        "gate_failures": failures,
        "cases": case_results,
    }


def _escape_markdown_cell(value: Any) -> str:
    return str(value).replace("|", "\\|").replace("\r", " ").replace("\n", " ")


def _gate_passed(
    metric: dict[str, Any],
    gate: dict[str, float | int],
) -> bool:
    value = metric["value"]
    return not (
        ("minimum" in gate and value < gate["minimum"])
        or ("maximum" in gate and value > gate["maximum"])
    )


def _metric_display(metric: dict[str, Any]) -> str:
    if "denominator" in metric:
        return (
            f"{metric['numerator']}/{metric['denominator']} "
            f"({metric['value']:.1%})"
        )
    return str(metric["value"])


def _gate_display(gate: dict[str, float | int]) -> str:
    if "minimum" in gate:
        minimum = gate["minimum"]
        return f">= {minimum:.0%}" if isinstance(minimum, float) else f">= {minimum}"
    maximum = gate["maximum"]
    return f"<= {maximum:.0%}" if isinstance(maximum, float) else f"<= {maximum}"


def render_markdown(report: dict[str, Any]) -> str:
    """Render one report without recomputing any benchmark metric."""

    status = "통과" if report["passed"] else "실패"
    counts = report["counts"]
    lines = [
        "# 금융 SOS 평가 벤치마크 결과",
        "",
        f"- 실행 시각(UTC): `{_escape_markdown_cell(report['generated_at'])}`",
        f"- Fixture 버전: `{_escape_markdown_cell(report['fixture_version'])}`",
        (
            f"- 시나리오: 총 {counts['total']}개 "
            f"(사기 {counts['fraud']}개, 정상 {counts['normal']}개)"
        ),
        f"- 전체 결과: **{status}**",
        "",
        "## 평가 지표",
        "",
        "| 평가 항목 | 결과 | 기준 | 판정 |",
        "| --- | ---: | ---: | --- |",
    ]
    for metric_name, metric in report["metrics"].items():
        gate = report["quality_gates"][metric_name]
        metric_status = "통과" if _gate_passed(metric, gate) else "실패"
        lines.append(
            "| {label} | {result} | {target} | {status} |".format(
                label=METRIC_LABELS.get(metric_name, metric_name),
                result=_metric_display(metric),
                target=_gate_display(gate),
                status=metric_status,
            )
        )

    kind_counts = Counter(item["kind"] for item in report["cases"])
    channel_counts = Counter(
        channel for item in report["cases"] for channel in item.get("channels", [])
    )
    family_counts = Counter(
        families[0]
        for item in report["cases"]
        if (families := item.get("expected_fraud_families", []))
    )
    lines.extend(
        [
            "",
            "## 시나리오 분포",
            "",
            "| 구분 | 값 | 건수 |",
            "| --- | --- | ---: |",
        ]
    )
    for kind, count in sorted(kind_counts.items()):
        lines.append(f"| 종류 | {_escape_markdown_cell(kind)} | {count} |")
    for channel, count in sorted(channel_counts.items()):
        lines.append(f"| 연락 경로 | {_escape_markdown_cell(channel)} | {count} |")
    for family, count in sorted(family_counts.items()):
        lines.append(f"| 대표 사기군 | {_escape_markdown_cell(family)} | {count} |")

    failed_cases: list[tuple[dict[str, Any], str]] = []
    for case in report["cases"]:
        if case.get("execution_error"):
            failed_cases.append((case, case["execution_error"]))
            continue
        failed_axes = [
            axis
            for axis, score in case.get("scores", {}).items()
            if not score.get("passed", False)
        ]
        if failed_axes:
            failed_cases.append((case, ", ".join(failed_axes)))

    lines.extend(["", "## 실패 사례", ""])
    if failed_cases:
        lines.extend(
            [
                "| 사례 ID | 종류 | 설명 | 실패 항목 |",
                "| --- | --- | --- | --- |",
            ]
        )
        for case, reason in failed_cases:
            lines.append(
                "| {id} | {kind} | {description} | {reason} |".format(
                    id=_escape_markdown_cell(case["id"]),
                    kind=_escape_markdown_cell(case["kind"]),
                    description=_escape_markdown_cell(case["description"]),
                    reason=_escape_markdown_cell(reason),
                )
            )
    else:
        lines.append("실패 사례가 없습니다.")

    if report.get("gate_failures"):
        lines.extend(["", "## 미달한 품질 기준", ""])
        lines.extend(
            f"- `{_escape_markdown_cell(item)}`"
            for item in report["gate_failures"]
        )

    lines.extend(
        [
            "",
            "## 범위와 한계",
            "",
            "- OCR 이미지 인식 정확도는 이 오프라인 벤치마크 범위에 포함하지 않습니다.",
            "- Google Web Risk와 NAVER API HUB 등 외부 제공자 정확도는 측정하지 않습니다.",
            "- 이 결과는 24개 대표 입력의 회귀 품질이며 사기 여부를 법적으로 확정하지 않습니다.",
            "",
        ]
    )
    return "\n".join(lines)


def write_reports(
    report: dict[str, Any],
    json_path: str | Path,
    markdown_path: str | Path,
) -> None:
    json_output = Path(json_path)
    markdown_output = Path(markdown_path)
    json_output.parent.mkdir(parents=True, exist_ok=True)
    markdown_output.parent.mkdir(parents=True, exist_ok=True)
    json_output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    markdown_output.write_text(render_markdown(report), encoding="utf-8")
