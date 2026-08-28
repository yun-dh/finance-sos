"""Evidence-bound Luna enrichment for the internal case search profile.

This module deliberately treats the model as a taxonomy classifier, not a
fact finder. Every accepted value has to quote a literal phrase from the
sanitized user input and cannot describe a completed victim action or loss.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

import httpx

from app.schemas import AnalyzeRequest
from app.services.case_profile import CASE_PROFILE_FIELDS, CaseProfile
from app.services.ocr import mask_sensitive_data


OPENAI_RESPONSES_URL = "https://api.openai.com/v1/responses"
LUNA_MODEL = "gpt-5.6-luna"
HTTP_TIMEOUT_SECONDS = 12.0
TAXONOMY_PATH = Path(__file__).resolve().parents[2] / "data" / "cases" / "fraud_taxonomy.json"
LLM_ALLOWED_FIELDS = frozenset(
    {
        "fraud_family",
        "impersonated_entity",
        "lure",
        "contact_channels",
        "requested_actions",
        "attack_techniques",
        "target_assets",
        "urgency_tactics",
    }
)
URL_WITH_QUERY_PATTERN = re.compile(r"https?://[^\s<>]+", re.IGNORECASE)


def _taxonomy_values() -> dict[str, frozenset[str]]:
    try:
        raw = json.loads(TAXONOMY_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    fields = raw.get("fields", {}) if isinstance(raw, dict) else {}
    return {
        field: frozenset(values.get("values", {}).keys())
        for field, values in fields.items()
        if isinstance(values, dict)
    }


def _taxonomy_prompt() -> str:
    values = _taxonomy_values()
    return json.dumps({field: sorted(field_values) for field, field_values in values.items()}, ensure_ascii=False)


def response_output_text(payload: Any) -> str:
    """Extract assistant text from a raw REST Responses API payload."""
    if not isinstance(payload, dict):
        return ""
    direct = payload.get("output_text")
    if isinstance(direct, str) and direct.strip():
        return direct
    output = payload.get("output", [])
    if not isinstance(output, list):
        return ""
    texts: list[str] = []
    for item in output:
        if not isinstance(item, dict) or item.get("type") != "message":
            continue
        content = item.get("content", [])
        if not isinstance(content, list):
            continue
        for block in content:
            if isinstance(block, dict) and block.get("type") == "output_text":
                text = block.get("text")
                if isinstance(text, str) and text.strip():
                    texts.append(text)
    return "\n".join(texts)


def sanitize_profile_input(request: AnalyzeRequest) -> str:
    """Keep only masked text needed to classify semantics; never send raw OCR."""
    text_parts = [str(value) for value in request.additional_info.values() if str(value).strip()]
    if request.ocr_text.strip():
        text_parts.append(request.ocr_text)
    text = mask_sensitive_data("\n".join(text_parts))

    def strip_query(match: re.Match[str]) -> str:
        return match.group(0).split("?", 1)[0]

    return URL_WITH_QUERY_PATTERN.sub(strip_query, text)[:4000]


def merge_profiles(base: CaseProfile, supplement: CaseProfile) -> CaseProfile:
    """Union values, preserving all directly/rule-derived values."""
    merged = {
        field: tuple(dict.fromkeys((*getattr(base, field), *getattr(supplement, field))))
        for field in CASE_PROFILE_FIELDS
    }
    return CaseProfile(**merged)


def validate_profile_suggestions(raw: Any, evidence_text: str) -> CaseProfile:
    """Discard anything outside taxonomy, missing literal evidence, or forbidden state fields."""
    allowed_values = _taxonomy_values()
    accepted: dict[str, list[str]] = {field: [] for field in CASE_PROFILE_FIELDS}
    suggestions = raw.get("suggestions", []) if isinstance(raw, dict) else []
    if not isinstance(suggestions, list):
        return CaseProfile()

    normalized_text = evidence_text.casefold()
    for item in suggestions:
        if not isinstance(item, dict):
            continue
        field = item.get("field")
        value = item.get("value")
        evidence = item.get("evidence")
        if not isinstance(field, str) or field not in LLM_ALLOWED_FIELDS:
            continue
        if not isinstance(value, str) or value not in allowed_values.get(field, frozenset()):
            continue
        if not isinstance(evidence, str) or not evidence.strip():
            continue
        if evidence.casefold() not in normalized_text:
            continue
        if value not in accepted[field]:
            accepted[field].append(value)
    return CaseProfile(**{field: tuple(values) for field, values in accepted.items()})


class LunaProfileEnricher:
    def __init__(self, *, client: httpx.Client | None = None) -> None:
        self.client = client

    def enrich(self, request: AnalyzeRequest) -> CaseProfile:
        api_key = os.getenv("OPENAI_API_KEY", "").strip()
        evidence_text = sanitize_profile_input(request)
        if not api_key or not evidence_text:
            return CaseProfile()
        try:
            response = self._post(api_key, evidence_text)
            response.raise_for_status()
            payload = response.json()
            parsed = json.loads(response_output_text(payload))
        except (httpx.HTTPError, ValueError, TypeError, json.JSONDecodeError):
            return CaseProfile()
        return validate_profile_suggestions(parsed, evidence_text)

    def _post(self, api_key: str, evidence_text: str) -> httpx.Response:
        payload = {
            "model": LUNA_MODEL,
            "input": [
                {
                    "role": "system",
                    "content": (
                        "You classify Korean fraud-report text into the supplied taxonomy. "
                        "Do not infer unmentioned facts. Return only JSON with suggestions; "
                        "each item needs field, value, and an exact evidence substring. "
                        "Never output victim_actions, compromise_states, or payment_methods. "
                        f"Allowed taxonomy values: {_taxonomy_prompt()}"
                    ),
                },
                {"role": "user", "content": f"입력:\n{evidence_text}"},
            ],
            "text": {"format": {"type": "json_object"}},
        }
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        if self.client is not None:
            return self.client.post(OPENAI_RESPONSES_URL, headers=headers, json=payload, timeout=HTTP_TIMEOUT_SECONDS)
        with httpx.Client() as client:
            return client.post(OPENAI_RESPONSES_URL, headers=headers, json=payload, timeout=HTTP_TIMEOUT_SECONDS)
