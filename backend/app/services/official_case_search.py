"""Official-domain-only web-search fallback for missing internal similar cases."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from urllib.parse import urlsplit
from typing import Any

import httpx

from app.services.case_profile import CASE_PROFILE_FIELDS, CaseProfile
from app.services.llm_case_profile import LUNA_MODEL, OPENAI_RESPONSES_URL, _taxonomy_values, response_output_text


ALLOWED_OFFICIAL_DOMAINS = (
    "kisa.or.kr", "boho.or.kr", "police.go.kr", "ecrm.police.go.kr",
    "fsc.go.kr", "fss.or.kr", "fine.fss.or.kr", "kca.go.kr", "privacy.go.kr",
)
WEB_SEARCH_TIMEOUT_SECONDS = 45.0
PROFILE_RELEVANCE_TERMS: dict[str, tuple[str, ...]] = {
    "online_trade_fraud": ("중고거래", "온라인 거래", "개인 간 거래", "직거래", "당근마켓"),
    "seller": ("판매자", "판매글", "거래 상대"),
    "off_platform_payment": ("플랫폼 밖", "외부 결제", "계좌이체", "송금", "입금", "재입금"),
    "institution_impersonation": ("기관 사칭", "금융기관 사칭", "경찰 사칭", "검찰 사칭"),
    "law_enforcement": ("경찰", "검찰", "법원", "수사기관"),
    "financial_institution": ("은행", "금융기관"),
    "delivery_scam": ("택배", "배송", "미배송"),
    "delivery_company": ("택배회사", "우체국", "배송"),
    "loan_fraud": ("대출", "저금리", "정책자금"),
    "investment_fraud": ("투자", "리딩방", "원금 보장"),
    "crypto_asset_fraud": ("가상자산", "코인", "거래소"),
    "malware_delivery": ("악성 앱", "앱 설치", "원격제어"),
    "romance_scam": ("로맨스", "연인", "친분", "체류비"),
    "transfer_money": ("계좌이체", "송금", "안전계좌"),
    "install_app": ("앱 설치", "악성 앱"),
    "remote_control": ("원격제어", "화면공유"),
    "click_link": ("링크", "URL"),
    "phishing_link": ("피싱 링크", "링크"),
}


@dataclass(frozen=True)
class ExternalOfficialCase:
    title: str
    description: str
    source_url: str
    institution: str
    published_at: str
    similar_reasons: tuple[str, ...]
    origin: str = "external_official_search"
    verification_status: str = "official_domain_verified"


def _taxonomy_labels() -> dict[str, dict[str, str]]:
    # The profile module owns taxonomy loading; labels are only for a safe code-built query.
    from pathlib import Path
    taxonomy_path = Path(__file__).resolve().parents[2] / "data" / "cases" / "fraud_taxonomy.json"
    try:
        raw = json.loads(taxonomy_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    fields = raw.get("fields", {}) if isinstance(raw, dict) else {}
    return {
        field: values.get("values", {})
        for field, values in fields.items()
        if isinstance(values, dict) and isinstance(values.get("values"), dict)
    }


def build_official_case_query(profile: CaseProfile) -> str:
    labels = _taxonomy_labels()
    parts: list[str] = []
    for field in (
        "fraud_family", "impersonated_entity", "lure", "contact_channels",
        "requested_actions", "attack_techniques", "urgency_tactics",
    ):
        for value in getattr(profile, field):
            label = labels.get(field, {}).get(value)
            if label and label not in parts:
                parts.append(label)
            for term in PROFILE_RELEVANCE_TERMS.get(value, ()):
                if term not in parts:
                    parts.append(term)
    return " ".join((*parts[:8], "금융사기 공식 사례"))


def _allowed_official_url(value: str) -> bool:
    parsed = urlsplit(value)
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or not host or not parsed.path or parsed.path == "/":
        return False
    return any(host == domain or host.endswith(f".{domain}") for domain in ALLOWED_OFFICIAL_DOMAINS)


def _profile_labels(profile: CaseProfile) -> set[str]:
    labels = _taxonomy_labels()
    return {
        labels.get(field, {}).get(value, "").casefold()
        for field in CASE_PROFILE_FIELDS
        for value in getattr(profile, field)
        if labels.get(field, {}).get(value)
    }


def _specific_profile_signals(profile: CaseProfile) -> tuple[tuple[str, ...], ...]:
    signals: list[tuple[str, ...]] = []
    labels = _taxonomy_labels()
    for field in ("fraud_family", "impersonated_entity", "lure", "requested_actions", "attack_techniques"):
        for value in getattr(profile, field):
            terms = PROFILE_RELEVANCE_TERMS.get(value, ())
            label = labels.get(field, {}).get(value, "")
            merged = tuple(dict.fromkeys((*terms, label)))
            if merged:
                signals.append(merged)
    return tuple(signals)


def validate_external_cases(raw: Any, *, source_urls: set[str], profile: CaseProfile) -> list[ExternalOfficialCase]:
    """Return at most three deduplicated source-backed official results."""
    allowed_values = _taxonomy_values()
    labels = _profile_labels(profile)
    required_signal_count = 2 if len(_specific_profile_signals(profile)) >= 2 else 1
    cases = raw.get("cases", []) if isinstance(raw, dict) else []
    accepted: list[ExternalOfficialCase] = []
    seen: set[str] = set()
    if not isinstance(cases, list):
        return accepted
    for item in cases:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title", "")).strip()
        description = str(item.get("description", "")).strip()
        source_url = str(item.get("source_url", "")).strip()
        institution = str(item.get("institution", "")).strip()
        if not title or not description or not institution or source_url in seen:
            continue
        if source_url not in source_urls or not _allowed_official_url(source_url):
            continue
        haystack = f"{title} {description}".casefold()
        reasons = item.get("similar_reasons", [])
        if not isinstance(reasons, list):
            reasons = []
        clean_reasons = tuple(str(reason).strip() for reason in reasons if str(reason).strip())[:3]
        matching_signals = sum(
            any(term.casefold() in haystack for term in signal)
            for signal in _specific_profile_signals(profile)
        )
        if labels and matching_signals < required_signal_count:
            continue
        seen.add(source_url)
        accepted.append(ExternalOfficialCase(title, description, source_url, institution, str(item.get("published_at", "")).strip(), clean_reasons))
        if len(accepted) == 3:
            break
    return accepted


def _collect_source_urls(value: Any) -> set[str]:
    urls: set[str] = set()
    if isinstance(value, dict):
        for key, item in value.items():
            if key in {"url", "source_url"} and isinstance(item, str) and _allowed_official_url(item):
                urls.add(item)
            else:
                urls.update(_collect_source_urls(item))
    elif isinstance(value, list):
        for item in value:
            urls.update(_collect_source_urls(item))
    return urls


class OfficialCaseSearch:
    def __init__(self, *, client: httpx.Client | None = None) -> None:
        self.client = client

    def search(self, profile: CaseProfile) -> list[ExternalOfficialCase]:
        api_key = os.getenv("OPENAI_API_KEY", "").strip()
        query = build_official_case_query(profile)
        if not api_key or query == "금융사기 공식 사례":
            return []
        try:
            response = self._post(api_key, query)
            response.raise_for_status()
            payload = response.json()
            raw_cases = json.loads(response_output_text(payload))
            return validate_external_cases(raw_cases, source_urls=_collect_source_urls(payload), profile=profile)
        except (httpx.HTTPError, ValueError, TypeError, json.JSONDecodeError):
            return []

    def _post(self, api_key: str, query: str) -> httpx.Response:
        payload = {
            "model": LUNA_MODEL,
            "input": (
                "Find 1 to 3 Korean official fraud-case pages relevant to this query. "
                "Return JSON only: {cases:[{title,description,source_url,institution,published_at,similar_reasons}]}. "
                "Do not invent case flow or facts. Each source_url must be a source used by web search.\n"
                f"Query: {query}"
            ),
            "tools": [{"type": "web_search", "filters": {"allowed_domains": list(ALLOWED_OFFICIAL_DOMAINS)}}],
            "include": ["web_search_call.action.sources"],
        }
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        if self.client is not None:
            return self.client.post(OPENAI_RESPONSES_URL, headers=headers, json=payload, timeout=WEB_SEARCH_TIMEOUT_SECONDS)
        with httpx.Client() as client:
            return client.post(OPENAI_RESPONSES_URL, headers=headers, json=payload, timeout=WEB_SEARCH_TIMEOUT_SECONDS)
