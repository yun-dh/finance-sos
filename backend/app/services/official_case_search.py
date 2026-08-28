"""Official-domain-only web-search fallback for missing internal similar cases."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from urllib.parse import urlsplit
from typing import Any

import httpx

from app.services.case_profile import CASE_PROFILE_FIELDS, CaseProfile
from app.services.llm_case_profile import HTTP_TIMEOUT_SECONDS, LUNA_MODEL, OPENAI_RESPONSES_URL, _taxonomy_values


ALLOWED_OFFICIAL_DOMAINS = (
    "kisa.or.kr", "boho.or.kr", "police.go.kr", "ecrm.police.go.kr",
    "fsc.go.kr", "fss.or.kr", "fine.fss.or.kr", "kca.go.kr", "privacy.go.kr",
)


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


def validate_external_cases(raw: Any, *, source_urls: set[str], profile: CaseProfile) -> list[ExternalOfficialCase]:
    """Return at most three deduplicated source-backed official results."""
    allowed_values = _taxonomy_values()
    labels = _profile_labels(profile)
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
        if labels and not any(label and label in haystack for label in labels) and not any(reason.casefold() in haystack for reason in clean_reasons):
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
            output_text = payload.get("output_text", "") if isinstance(payload, dict) else ""
            raw_cases = json.loads(output_text) if isinstance(output_text, str) else {}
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
            "text": {"format": {"type": "json_object"}},
        }
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        if self.client is not None:
            return self.client.post(OPENAI_RESPONSES_URL, headers=headers, json=payload, timeout=HTTP_TIMEOUT_SECONDS)
        with httpx.Client() as client:
            return client.post(OPENAI_RESPONSES_URL, headers=headers, json=payload, timeout=HTTP_TIMEOUT_SECONDS)
