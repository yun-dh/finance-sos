from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from app.services.case_profile import CASE_PROFILE_FIELDS, CaseProfile


DEFAULT_CASES_DIR = Path(__file__).resolve().parents[1] / "data" / "cases"
DEFAULT_MANIFEST_PATH = Path(__file__).resolve().parents[1] / "data" / "case_sources" / "official_case_sources.json"
DEFAULT_RETIRED_IDS_PATH = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "retired_case_ids.json"
DEFAULT_COVERAGE_PATH = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "case_catalog_coverage.json"
OFFICIAL_SOURCE_DOMAINS = {
    "police.go.kr",
    "ecrm.police.go.kr",
    "fsc.go.kr",
    "fss.or.kr",
    "fine.fss.or.kr",
    "kisa.or.kr",
    "boho.or.kr",
    "krcert.or.kr",
    "kfb.or.kr",
    "kofia.or.kr",
    "crefia.or.kr",
    "gov.kr",
}
EVIDENCE_TYPES = {
    "observed_incident",
    "official_warning",
    "crime_definition",
}
VERIFICATION_STATUS = "verified"


@dataclass(frozen=True)
class ValidationIssue:
    code: str
    location: str
    message: str


@dataclass(frozen=True)
class ValidationReport:
    structural_issues: tuple[ValidationIssue, ...]
    coverage_issues: tuple[ValidationIssue, ...]

    @property
    def ok(self) -> bool:
        return not self.structural_issues and not self.coverage_issues


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _normalize(value: str | list[str]) -> str:
    if isinstance(value, list):
        value = "\n".join(value)
    return re.sub(r"\s+", "", value).casefold()


def _is_official_host(host: str) -> bool:
    return any(host == domain or host.endswith(f".{domain}") for domain in OFFICIAL_SOURCE_DOMAINS)


def _valid_date(value: object) -> bool:
    if not isinstance(value, str):
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def _valid_undated_source(case: dict[str, Any]) -> bool:
    return case.get("published_at") is None and _valid_date(case.get("retrieved_at"))


def _issue(code: str, location: str, message: str) -> ValidationIssue:
    return ValidationIssue(code=code, location=location, message=message)


def _load_cases(cases_dir: Path) -> tuple[list[tuple[Path, dict[str, Any]]], list[ValidationIssue]]:
    cases: list[tuple[Path, dict[str, Any]]] = []
    issues: list[ValidationIssue] = []
    for path in sorted(cases_dir.glob("*.json")):
        if path.name == "fraud_taxonomy.json":
            continue
        raw = _read_json(path)
        raw_cases = raw.get("cases") if isinstance(raw, dict) else None
        if not isinstance(raw_cases, list):
            issues.append(_issue("invalid_case_file", str(path), "'cases' 목록이 필요합니다."))
            continue
        for index, item in enumerate(raw_cases):
            if isinstance(item, dict):
                cases.append((path, item))
            else:
                issues.append(_issue("invalid_case_record", f"{path}:{index}", "사례는 객체여야 합니다."))
    return cases, issues


def _manifest_records(manifest_path: Path) -> tuple[list[dict[str, Any]], list[ValidationIssue]]:
    raw = _read_json(manifest_path)
    if not isinstance(raw, dict) or not isinstance(raw.get("sources"), list):
        return [], [_issue("invalid_manifest", str(manifest_path), "'sources' 목록이 필요합니다.")]
    records = [source for source in raw["sources"] if isinstance(source, dict)]
    invalid_count = len(raw["sources"]) - len(records)
    issues = []
    if invalid_count:
        issues.append(_issue("invalid_manifest", str(manifest_path), "모든 source 항목은 객체여야 합니다."))
    return records, issues


def _retired_case_ids(path: Path | None) -> tuple[set[str], list[ValidationIssue]]:
    if path is None:
        return set(), []
    raw = _read_json(path)
    values = raw.get("retired_case_ids") if isinstance(raw, dict) else None
    if not isinstance(values, list) or not all(isinstance(item, str) and item.strip() for item in values):
        return set(), [_issue("invalid_retired_case_ids", str(path), "'retired_case_ids' 문자열 목록이 필요합니다.")]
    return set(values), []


def validate_catalog(
    cases_dir: Path,
    manifest_path: Path,
    coverage_path: Path,
    *,
    check_coverage: bool = True,
    retired_ids_path: Path | None = None,
) -> ValidationReport:
    structural: list[ValidationIssue] = []
    coverage: list[ValidationIssue] = []
    taxonomy_raw = _read_json(cases_dir / "fraud_taxonomy.json")
    taxonomy_fields = taxonomy_raw.get("fields") if isinstance(taxonomy_raw, dict) else None
    if not isinstance(taxonomy_fields, dict):
        structural.append(_issue("invalid_taxonomy", str(cases_dir / "fraud_taxonomy.json"), "fields 객체가 필요합니다."))
        taxonomy_values: dict[str, set[str]] = {}
    else:
        taxonomy_values = {
            field: set(definition.get("values", {}))
            for field, definition in taxonomy_fields.items()
            if isinstance(definition, dict) and isinstance(definition.get("values"), dict)
        }

    retired_case_ids, retired_issues = _retired_case_ids(retired_ids_path)
    structural.extend(retired_issues)
    loaded_cases, load_issues = _load_cases(cases_dir)
    structural.extend(load_issues)
    seen_ids: dict[str, str] = {}
    seen_titles: dict[str, str] = {}
    seen_flows: dict[str, str] = {}
    family_counts: Counter[str] = Counter()
    contact_channels: set[str] = set()
    requested_actions: set[str] = set()

    for path, case in loaded_cases:
        case_id = case.get("case_id")
        location = f"{path}:{case_id if isinstance(case_id, str) else '?'}"
        for field in (
            "case_id",
            "title",
            "case_summary",
            "flow",
            "features",
            "source_url",
            "institution",
            "published_at",
            "source_type",
            "evidence_type",
            "evidence_summary",
            "verification_status",
            "verified_at",
            "profile",
        ):
            if field not in case:
                structural.append(_issue("missing_case_field", location, f"'{field}' 필드가 필요합니다."))
        if not isinstance(case_id, str) or not case_id.strip():
            structural.append(_issue("invalid_case_id", location, "case_id는 비어 있지 않은 문자열이어야 합니다."))
            continue
        if case_id in seen_ids:
            structural.append(_issue("duplicate_case_id", location, f"'{case_id}'가 {seen_ids[case_id]}와 중복됩니다."))
        else:
            seen_ids[case_id] = location
        if case_id in retired_case_ids:
            structural.append(_issue("retired_case_id_active", location, f"'{case_id}'는 병합·퇴역 처리된 사례입니다."))
        title = case.get("title")
        if isinstance(title, str) and title.strip():
            normalized_title = _normalize(title)
            if normalized_title in seen_titles:
                structural.append(_issue("duplicate_normalized_title", location, f"제목이 {seen_titles[normalized_title]}와 중복됩니다."))
            else:
                seen_titles[normalized_title] = location
        flow = case.get("flow")
        if not isinstance(flow, list) or not all(isinstance(step, str) and step.strip() for step in flow) or not 3 <= len(flow) <= 5:
            structural.append(_issue("invalid_flow", location, "flow는 3~5개의 비어 있지 않은 단계여야 합니다."))
        else:
            normalized_flow = _normalize(flow)
            if normalized_flow in seen_flows:
                structural.append(_issue("duplicate_normalized_flow", location, f"흐름이 {seen_flows[normalized_flow]}와 중복됩니다."))
            else:
                seen_flows[normalized_flow] = location
        source_url = case.get("source_url")
        parsed = urlsplit(source_url) if isinstance(source_url, str) else None
        if not parsed or parsed.scheme != "https":
            structural.append(_issue("source_url_not_https", location, "사례 출처 URL은 HTTPS여야 합니다."))
        elif not _is_official_host(parsed.hostname or ""):
            structural.append(_issue("source_url_not_official", location, "사례 출처 URL은 허용된 공식 도메인이어야 합니다."))
        published_at = case.get("published_at")
        if published_at is None and not _valid_undated_source(case):
            structural.append(_issue("missing_retrieved_at", location, "게시일이 없으면 retrieved_at은 YYYY-MM-DD여야 합니다."))
        elif published_at is not None and not _valid_date(published_at):
            structural.append(_issue("invalid_date", location, "published_at은 YYYY-MM-DD여야 합니다."))
        evidence_type = case.get("evidence_type")
        if evidence_type not in EVIDENCE_TYPES:
            structural.append(_issue("invalid_evidence_type", location, "evidence_type이 허용된 값이 아닙니다."))
        if not isinstance(case.get("evidence_summary"), str) or not case["evidence_summary"].strip():
            structural.append(_issue("invalid_evidence_summary", location, "evidence_summary는 비어 있지 않은 문자열이어야 합니다."))
        if case.get("verification_status") != VERIFICATION_STATUS:
            structural.append(_issue("invalid_verification_status", location, "활성 사례의 verification_status는 verified여야 합니다."))
        if not _valid_date(case.get("verified_at")):
            structural.append(_issue("invalid_verified_at", location, "verified_at은 YYYY-MM-DD여야 합니다."))
        try:
            profile = CaseProfile.from_raw(case.get("profile"), require_all_fields=True)
        except ValueError as exc:
            structural.append(_issue("invalid_profile", location, str(exc)))
            continue
        if evidence_type == "official_warning" and profile.victim_actions:
            structural.append(_issue("invalid_warning_victim_actions", location, "공식 주의보는 실제 피해자 행동을 기록할 수 없습니다."))
        for field, values in profile.as_dict().items():
            unknown = set(values).difference(taxonomy_values.get(field, set()))
            if unknown:
                structural.append(_issue("unknown_taxonomy_value", location, f"{field}: {', '.join(sorted(unknown))}"))
        if len(profile.fraud_family) == 1:
            family_counts[profile.fraud_family[0]] += 1
        contact_channels.update(profile.contact_channels)
        requested_actions.update(profile.requested_actions)

    if check_coverage:
        coverage_raw = _read_json(coverage_path)
        if not isinstance(coverage_raw, dict):
            coverage.append(_issue("invalid_coverage_fixture", str(coverage_path), "coverage 객체가 필요합니다."))
        else:
            minimum_total = coverage_raw.get("minimum_total")
            if isinstance(minimum_total, int) and len(loaded_cases) < minimum_total:
                coverage.append(_issue("coverage_total_gap", str(coverage_path), f"사례 수 {len(loaded_cases)}개, 최소 {minimum_total}개 필요"))
            for family, minimum in coverage_raw.get("minimum_by_fraud_family", {}).items():
                if family_counts[family] < minimum:
                    coverage.append(_issue("coverage_family_gap", family, f"{family_counts[family]}개, 최소 {minimum}개 필요"))
            missing_channels = set(coverage_raw.get("required_contact_channels", [])).difference(contact_channels)
            if missing_channels:
                coverage.append(_issue("coverage_channel_gap", str(coverage_path), f"누락 채널: {', '.join(sorted(missing_channels))}"))
            missing_actions = set(coverage_raw.get("required_requested_actions", [])).difference(requested_actions)
            if missing_actions:
                coverage.append(_issue("coverage_action_gap", str(coverage_path), f"누락 요구행동: {', '.join(sorted(missing_actions))}"))

    return ValidationReport(tuple(structural), tuple(coverage))


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate the official fraud case catalog.")
    parser.add_argument("--cases-dir", type=Path, default=DEFAULT_CASES_DIR)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST_PATH)
    parser.add_argument("--retired-ids", type=Path, default=DEFAULT_RETIRED_IDS_PATH)
    parser.add_argument("--coverage", type=Path, default=DEFAULT_COVERAGE_PATH)
    parser.add_argument("--skip-coverage", action="store_true")
    args = parser.parse_args()
    report = validate_catalog(
        args.cases_dir,
        args.manifest,
        args.coverage,
        check_coverage=not args.skip_coverage,
        retired_ids_path=args.retired_ids,
    )
    for heading, issues in (("Structural/source errors", report.structural_issues), ("Coverage gaps", report.coverage_issues)):
        print(f"{heading}: {len(issues)}")
        for issue in issues:
            print(f"- [{issue.code}] {issue.location}: {issue.message}")
    return 0 if report.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
