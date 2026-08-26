import json
from pathlib import Path

from scripts.validate_case_catalog import validate_catalog


def _taxonomy() -> dict:
    fields = {
        "fraud_family": {"demo_family": "데모 유형"},
        "impersonated_entity": {"demo_entity": "데모 기관"},
        "lure": {"demo_lure": "데모 미끼"},
        "contact_channels": {"phone": "전화"},
        "requested_actions": {"transfer_money": "송금"},
        "attack_techniques": {"impersonation": "사칭"},
        "target_assets": {"money": "금전"},
        "payment_methods": {"bank_transfer": "계좌이체"},
        "victim_actions": {"transfer_completed": "송금 완료"},
        "compromise_states": {"financial_loss": "금전 피해"},
        "urgency_tactics": {"time_pressure": "시간 압박"},
    }
    return {"version": 1, "fields": {key: {"values": values} for key, values in fields.items()}}


def _case(case_id: str = "case_one") -> dict:
    return {
        "case_id": case_id,
        "title": "데모 사기 사례",
        "case_summary": "공식 원문으로 확인한 데모 사례입니다.",
        "flow": ["전화 연락", "송금 요구", "계좌 이체"],
        "features": ["전화", "송금"],
        "source_url": "https://www.police.go.kr/example",
        "institution": "경찰청",
        "published_at": "2026-08-26",
        "source_type": "공식 사례",
        "profile": {
            "fraud_family": ["demo_family"],
            "impersonated_entity": ["demo_entity"],
            "lure": ["demo_lure"],
            "contact_channels": ["phone"],
            "requested_actions": ["transfer_money"],
            "attack_techniques": ["impersonation"],
            "target_assets": ["money"],
            "payment_methods": ["bank_transfer"],
            "victim_actions": ["transfer_completed"],
            "compromise_states": ["financial_loss"],
            "urgency_tactics": ["time_pressure"],
        },
    }


def _source(supported_case_ids: list[str], **overrides: object) -> dict:
    source = {
        "source_id": "police_demo_source",
        "title": "경찰청 데모 원문",
        "institution": "경찰청",
        "source_url": "https://www.police.go.kr/example",
        "published_at": "2026-08-26",
        "verified_at": "2026-08-26",
        "evidence_summary": "전화 접근, 송금 요구, 계좌이체 흐름을 직접 설명합니다.",
        "baseline_case_ids": [],
        "supported_case_ids": supported_case_ids,
    }
    source.update(overrides)
    return source


def _write_catalog(tmp_path: Path, cases: list[dict], sources: list[dict], *, taxonomy: dict | None = None) -> tuple[Path, Path, Path]:
    cases_dir = tmp_path / "cases"
    cases_dir.mkdir()
    (cases_dir / "cases.json").write_text(json.dumps({"cases": cases}), encoding="utf-8")
    taxonomy_path = cases_dir / "fraud_taxonomy.json"
    taxonomy_path.write_text(json.dumps(taxonomy or _taxonomy()), encoding="utf-8")
    manifest_path = tmp_path / "official_case_sources.json"
    manifest_path.write_text(json.dumps({"sources": sources}), encoding="utf-8")
    coverage_path = tmp_path / "coverage.json"
    coverage_path.write_text(json.dumps({"minimum_total": 0, "minimum_by_fraud_family": {}, "required_contact_channels": [], "required_requested_actions": []}), encoding="utf-8")
    return cases_dir, manifest_path, coverage_path


def _codes(report) -> set[str]:
    return {issue.code for issue in (*report.structural_issues, *report.coverage_issues)}


def test_valid_two_case_catalog_returns_no_errors(tmp_path: Path) -> None:
    first = _case("case_one")
    second = _case("case_two")
    second["title"] = "두 번째 데모 사기 사례"
    second["flow"] = ["문자 연락", "정보 요구", "정보 입력"]
    cases_dir, manifest_path, coverage_path = _write_catalog(
        tmp_path,
        [first, second],
        [_source(["case_one", "case_two"])],
    )

    report = validate_catalog(cases_dir, manifest_path, coverage_path)

    assert report.ok


def test_validator_reports_duplicate_case_id(tmp_path: Path) -> None:
    first = _case("same")
    second = _case("same")
    second["title"] = "다른 제목"
    second["flow"] = ["문자 연락", "정보 요구", "정보 입력"]
    cases_dir, manifest_path, coverage_path = _write_catalog(tmp_path, [first, second], [_source(["same"])])

    assert "duplicate_case_id" in _codes(validate_catalog(cases_dir, manifest_path, coverage_path))


def test_validator_reports_duplicate_normalized_title(tmp_path: Path) -> None:
    first = _case("one")
    second = _case("two")
    second["title"] = "데모  사기 사례"
    second["flow"] = ["문자 연락", "정보 요구", "정보 입력"]
    cases_dir, manifest_path, coverage_path = _write_catalog(tmp_path, [first, second], [_source(["one", "two"])])

    assert "duplicate_normalized_title" in _codes(validate_catalog(cases_dir, manifest_path, coverage_path))


def test_validator_reports_duplicate_normalized_flow(tmp_path: Path) -> None:
    first = _case("one")
    second = _case("two")
    second["title"] = "다른 제목"
    second["flow"] = ["전화  연락", "송금 요구", "계좌 이체"]
    cases_dir, manifest_path, coverage_path = _write_catalog(tmp_path, [first, second], [_source(["one", "two"])])

    assert "duplicate_normalized_flow" in _codes(validate_catalog(cases_dir, manifest_path, coverage_path))


def test_validator_reports_missing_manifest_mapping(tmp_path: Path) -> None:
    cases_dir, manifest_path, coverage_path = _write_catalog(tmp_path, [_case()], [])

    assert "missing_manifest_mapping" in _codes(validate_catalog(cases_dir, manifest_path, coverage_path))


def test_validator_reports_non_https_source(tmp_path: Path) -> None:
    case = _case()
    case["source_url"] = "http://www.police.go.kr/example"
    source = _source(["case_one"], source_url=case["source_url"])
    cases_dir, manifest_path, coverage_path = _write_catalog(tmp_path, [case], [source])

    assert "source_url_not_https" in _codes(validate_catalog(cases_dir, manifest_path, coverage_path))


def test_validator_reports_unofficial_source_domain(tmp_path: Path) -> None:
    case = _case()
    case["source_url"] = "https://example.com/case"
    source = _source(["case_one"], source_url=case["source_url"])
    cases_dir, manifest_path, coverage_path = _write_catalog(tmp_path, [case], [source])

    assert "source_url_not_official" in _codes(validate_catalog(cases_dir, manifest_path, coverage_path))


def test_validator_reports_more_than_three_new_cases_per_source(tmp_path: Path) -> None:
    cases = [_case(f"case_{index}") for index in range(4)]
    for index, case in enumerate(cases):
        case["title"] = f"데모 사례 {index}"
        case["flow"] = [f"접근 {index}", f"요구 {index}", f"결과 {index}"]
    cases_dir, manifest_path, coverage_path = _write_catalog(tmp_path, cases, [_source([case["case_id"] for case in cases])])

    assert "new_source_case_cap_exceeded" in _codes(validate_catalog(cases_dir, manifest_path, coverage_path))


def test_validator_reports_invalid_date(tmp_path: Path) -> None:
    source = _source(["case_one"], published_at="2026-13-40")
    cases_dir, manifest_path, coverage_path = _write_catalog(tmp_path, [_case()], [source])

    assert "invalid_date" in _codes(validate_catalog(cases_dir, manifest_path, coverage_path))


def test_validator_reports_unknown_taxonomy_value(tmp_path: Path) -> None:
    case = _case()
    case["profile"]["lure"] = ["not_in_taxonomy"]
    cases_dir, manifest_path, coverage_path = _write_catalog(tmp_path, [case], [_source(["case_one"])])

    assert "unknown_taxonomy_value" in _codes(validate_catalog(cases_dir, manifest_path, coverage_path))


def test_validator_reports_missing_profile_field(tmp_path: Path) -> None:
    case = _case()
    del case["profile"]["urgency_tactics"]
    cases_dir, manifest_path, coverage_path = _write_catalog(tmp_path, [case], [_source(["case_one"])])

    assert "invalid_profile" in _codes(validate_catalog(cases_dir, manifest_path, coverage_path))
