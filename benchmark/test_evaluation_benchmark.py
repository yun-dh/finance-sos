from __future__ import annotations

import json

import pytest

from evaluation.benchmark import (
    BenchmarkValidationError,
    aggregate_metrics,
    evaluate_benchmark,
    evaluate_quality_gates,
    evaluate_questions,
    evaluate_scenario,
    load_benchmark,
    render_markdown,
    validate_benchmark,
    write_reports,
)


ACTIVE_CASE_ID = "kisa_smishing_delivery_001"


def valid_scenario(case_id: str = "fraud_case") -> dict:
    return {
        "id": case_id,
        "kind": "fraud",
        "description": "대표 사기 입력",
        "request": {
            "situation": "suspicious",
            "channels": ["message"],
            "answers": {"financial_loss": "none"},
            "additional_info": {},
            "ocr_text": "택배 배송조회 링크를 확인하세요.",
        },
        "question_expectation": {
            "required_ids": ["financial_loss"],
            "forbidden_ids": ["trade_status"],
            "max_questions": 6,
        },
        "retrieval_expectation": {
            "acceptable_case_ids": [ACTIVE_CASE_ID],
            "expected_fraud_families": ["delivery_scam"],
            "expect_no_case": False,
        },
        "risk_expectation": {
            "level": "unclear",
            "safety_critical": False,
        },
        "guidance_expectation": {
            "required_action_titles": [
                "링크·앱 사용을 멈추고 공식 번호로 확인하기"
            ],
            "required_source_topics": ["smishing_quishing"],
            "required_contact_terms": [],
            "forbidden_source_topics": [],
        },
    }


def validate_small(document: dict, *, active_case_ids: set[str] | None = None) -> None:
    validate_benchmark(
        document,
        active_case_ids=active_case_ids,
        require_canonical_distribution=False,
    )


def test_validate_benchmark_accepts_a_structurally_complete_scenario() -> None:
    validate_small(
        {"version": "1.0", "scenarios": [valid_scenario()]},
        active_case_ids={ACTIVE_CASE_ID},
    )


def test_validate_benchmark_rejects_duplicate_ids() -> None:
    scenario = valid_scenario()
    document = {"version": "1.0", "scenarios": [scenario, scenario]}

    with pytest.raises(BenchmarkValidationError, match="duplicate scenario id"):
        validate_small(document, active_case_ids={ACTIVE_CASE_ID})


def test_validate_benchmark_rejects_unknown_case_ids() -> None:
    document = {"version": "1.0", "scenarios": [valid_scenario()]}

    with pytest.raises(BenchmarkValidationError, match="unknown active case id"):
        validate_small(document, active_case_ids=set())


def test_validate_benchmark_rejects_non_unclear_normal_risk() -> None:
    scenario = valid_scenario("normal_case")
    scenario["kind"] = "normal"
    scenario["risk_expectation"]["level"] = "caution"
    scenario["retrieval_expectation"] = {
        "acceptable_case_ids": [],
        "expected_fraud_families": [],
        "expect_no_case": True,
    }

    with pytest.raises(BenchmarkValidationError, match="normal.*unclear"):
        validate_small({"version": "1.0", "scenarios": [scenario]})


def test_validate_benchmark_requires_the_canonical_distribution() -> None:
    document = {"version": "1.0", "scenarios": [valid_scenario()]}

    with pytest.raises(BenchmarkValidationError, match="exactly 24"):
        validate_benchmark(document, active_case_ids={ACTIVE_CASE_ID})


def test_evaluate_questions_replays_answers_until_triage_completes() -> None:
    scenario = valid_scenario()
    scenario["request"]["answers"] = {
        "financial_loss": "none",
        "exposed_info": ["none"],
        "requested_action": ["none"],
        "caller_claim": "unknown",
    }
    scenario["request"]["ocr_text"] = ""
    scenario["question_expectation"] = {
        "required_ids": ["financial_loss", "exposed_info", "requested_action"],
        "forbidden_ids": ["trade_status", "app_action"],
        "max_questions": 6,
    }

    result = evaluate_questions(scenario)

    assert result["asked_ids"][:3] == [
        "financial_loss",
        "exposed_info",
        "requested_action",
    ]
    assert result["required_missing"] == []
    assert result["forbidden_asked"] == []
    assert result["completed"] is True
    assert result["passed"] is True


def test_evaluate_questions_reports_an_unanswerable_unexpected_question() -> None:
    scenario = valid_scenario()
    scenario["request"]["answers"] = {"financial_loss": "none"}
    scenario["question_expectation"]["max_questions"] = 4

    result = evaluate_questions(scenario)

    assert result["unexpected_without_answer"] == ["exposed_info"]
    assert result["completed"] is False
    assert result["passed"] is False


def test_evaluate_questions_reports_missing_required_safety_questions() -> None:
    scenario = valid_scenario()
    scenario["request"]["answers"] = {"financial_loss": "none"}
    scenario["question_expectation"] = {
        "required_ids": ["financial_loss", "exposed_info"],
        "forbidden_ids": [],
        "max_questions": 1,
    }

    result = evaluate_questions(scenario)

    assert result["safety_misses"] == ["exposed_info"]
    assert result["limit_exceeded"] is True


def delivery_smishing_scenario() -> dict:
    scenario = valid_scenario("delivery_smishing_link_clicked")
    scenario["request"] = {
        "situation": "suspicious",
        "channels": ["message"],
        "answers": {
            "financial_loss": "none",
            "exposed_info": ["none"],
            "digital_action": ["link_clicked"],
        },
        "additional_info": {},
        "ocr_text": "택배 배송조회 링크를 눌렀어요.",
    }
    scenario["question_expectation"] = {
        "required_ids": ["financial_loss", "exposed_info", "digital_action"],
        "forbidden_ids": ["trade_status", "app_action"],
        "max_questions": 6,
    }
    scenario["risk_expectation"] = {
        "level": "caution",
        "safety_critical": False,
    }
    scenario["guidance_expectation"] = {
        "required_action_titles": [
            "링크·앱 사용을 멈추고 공식 번호로 확인하기"
        ],
        "required_source_topics": ["smishing_quishing"],
        "required_contact_terms": [],
        "forbidden_source_topics": ["card_payment"],
    }
    return scenario


def passing_metric_document() -> dict[str, dict]:
    return {
        "question_case_pass_rate": {"value": 1.0, "numerator": 24, "denominator": 24},
        "question_safety_misses": {"value": 0},
        "retrieval_top1": {"value": 1.0, "numerator": 18, "denominator": 18},
        "retrieval_top3": {"value": 1.0, "numerator": 18, "denominator": 18},
        "normal_retrieval_false_matches": {"value": 0},
        "risk_accuracy": {"value": 1.0, "numerator": 24, "denominator": 24},
        "urgent_misses": {"value": 0},
        "normal_overtriage": {"value": 0},
        "guidance_case_pass_rate": {"value": 1.0, "numerator": 24, "denominator": 24},
        "guidance_safety_violations": {"value": 0},
    }


def test_evaluate_scenario_scores_all_four_axes() -> None:
    result = evaluate_scenario(delivery_smishing_scenario())

    assert set(result["scores"]) == {
        "questions",
        "retrieval",
        "risk",
        "guidance",
    }
    assert result["scores"]["retrieval"]["top3_hit"] is True
    assert result["scores"]["retrieval"]["expected_case_ids"] == [
        ACTIVE_CASE_ID
    ]
    assert result["scores"]["risk"]["actual"] == "caution"
    assert (
        "smishing_quishing"
        in result["scores"]["guidance"]["actual_topics"]
    )
    assert result["scores"]["guidance"]["expected_topics"] == [
        "smishing_quishing"
    ]
    assert result["scores"]["questions"]["expected_required_ids"] == [
        "financial_loss",
        "exposed_info",
        "digital_action",
    ]
    assert result["execution_error"] is None


def test_quality_gates_reject_urgent_misses_even_when_accuracy_is_high() -> None:
    metrics = passing_metric_document()
    metrics["urgent_misses"]["value"] = 1

    passed, failures = evaluate_quality_gates(metrics)

    assert passed is False
    assert any("urgent_misses" in item for item in failures)


def test_aggregate_metrics_keeps_execution_errors_in_denominators() -> None:
    failed = {
        "id": "failed_case",
        "kind": "fraud",
        "safety_critical": False,
        "scores": {},
        "execution_error": "boom",
    }

    metrics = aggregate_metrics([failed])

    assert metrics["question_case_pass_rate"] == {
        "value": 0.0,
        "numerator": 0,
        "denominator": 1,
    }
    assert metrics["risk_accuracy"]["denominator"] == 1


def test_evaluate_scenario_records_execution_errors() -> None:
    broken = delivery_smishing_scenario()
    del broken["request"]["situation"]

    result = evaluate_scenario(broken)

    assert result["id"] == "delivery_smishing_link_clicked"
    assert result["execution_error"]
    assert result["scores"] == {}


def test_evaluate_benchmark_aggregates_valid_scenarios() -> None:
    document = {"version": "test", "scenarios": [delivery_smishing_scenario()]}

    report = evaluate_benchmark(document, require_canonical_distribution=False)

    assert report["fixture_version"] == "test"
    assert report["counts"] == {"total": 1, "fraud": 1, "normal": 0}
    assert len(report["cases"]) == 1


def sample_report(*, passed: bool) -> dict:
    metrics = passing_metric_document()
    failures: list[str] = []
    cases = [
        {
            "id": "passing_case" if passed else "failed_case",
            "kind": "fraud",
            "description": "파이프 | 문자가 있는 설명",
            "channels": ["message"],
            "expected_fraud_families": ["delivery_scam"],
            "scores": {
                "questions": {"passed": passed},
                "retrieval": {"passed": passed},
                "risk": {"passed": passed},
                "guidance": {"passed": passed},
            },
            "execution_error": None,
        }
    ]
    if not passed:
        metrics["risk_accuracy"] = {
            "value": 0.0,
            "numerator": 0,
            "denominator": 1,
        }
        failures = ["risk_accuracy: 0.0 is below minimum 0.95"]
    return {
        "generated_at": "2026-08-28T00:00:00+00:00",
        "fixture_version": "test",
        "counts": {"total": 1, "fraud": 1, "normal": 0},
        "metrics": metrics,
        "quality_gates": {
            name: dict(gate)
            for name, gate in {
                "question_case_pass_rate": {"minimum": 0.90},
                "question_safety_misses": {"maximum": 0},
                "retrieval_top1": {"minimum": 0.75},
                "retrieval_top3": {"minimum": 0.90},
                "normal_retrieval_false_matches": {"maximum": 0},
                "risk_accuracy": {"minimum": 0.95},
                "urgent_misses": {"maximum": 0},
                "normal_overtriage": {"maximum": 0},
                "guidance_case_pass_rate": {"minimum": 0.90},
                "guidance_safety_violations": {"maximum": 0},
            }.items()
        },
        "passed": passed,
        "gate_failures": failures,
        "cases": cases,
    }


def test_render_markdown_includes_metrics_and_failed_cases() -> None:
    markdown = render_markdown(sample_report(passed=False))

    assert "# 금융 SOS 평가 벤치마크 결과" in markdown
    assert "질문 적합성" in markdown
    assert "사례 검색 Top-3" in markdown
    assert "failed_case" in markdown
    assert "전체 결과: **실패**" in markdown
    assert "파이프 \\| 문자가 있는 설명" in markdown


def test_write_reports_keeps_json_and_markdown_aggregates_in_sync(tmp_path) -> None:
    report = sample_report(passed=True)
    json_path = tmp_path / "nested" / "report.json"
    markdown_path = tmp_path / "nested" / "report.md"

    write_reports(report, json_path, markdown_path)

    written = json.loads(json_path.read_text(encoding="utf-8"))
    markdown = markdown_path.read_text(encoding="utf-8")
    assert written["metrics"] == report["metrics"]
    assert json_path.read_bytes().endswith(b"\n")
    assert "전체 결과: **통과**" in markdown


def test_fixture_has_approved_distribution_and_coverage() -> None:
    document = load_benchmark()
    scenarios = document["scenarios"]

    assert len(scenarios) == 24
    assert sum(item["kind"] == "fraud" for item in scenarios) == 18
    assert sum(item["kind"] == "normal" for item in scenarios) == 6
    channels = {
        channel
        for item in scenarios
        for channel in item["request"].get("channels", [])
    }
    assert {
        "message",
        "phone",
        "email",
        "web_qr",
        "app",
        "social_trade",
    } <= channels


def test_production_path_meets_benchmark_quality_gates() -> None:
    report = evaluate_benchmark(load_benchmark())

    assert report["passed"], "\n".join(report["gate_failures"])
