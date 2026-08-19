from __future__ import annotations

import html
import os
import re
from dataclasses import dataclass
from urllib.parse import urlsplit

import httpx

from app.schemas import (
    AnalyzeRequest,
    ExternalLookup,
    ExternalPhoneItem,
    ExternalPhoneResult,
    ExternalURLResult,
)


URL_PATTERN = re.compile(
    r"(?<![\w@])(?:https?://|www\.)[^\s<>\"'`]+",
    re.IGNORECASE,
)
PHONE_PATTERN = re.compile(
    r"(?<!\d)(?:"
    r"(?:\+?82[ -]?)?01[016789][ -]?\d{3,4}[ -]?\d{4}"
    r"|070[ -]?\d{4}[ -]?\d{4}"
    r"|02[ -]?\d{3,4}[ -]?\d{4}"
    r"|0(?:3[1-3]|4[1-4]|5[1-5]|6[1-4])[ -]?\d{3,4}[ -]?\d{4}"
    r"|050[2-8][ -]?\d{3,4}[ -]?\d{4}"
    r"|(?:060|080)[ -]?\d{3,4}[ -]?\d{4}"
    r")(?!\d)"
)
TRAILING_URL_PUNCTUATION = ".,!?;:)]}" + "'’”"
WEB_RISK_ENDPOINT = "https://webrisk.googleapis.com/v1/uris:search"
NAVER_ENDPOINT = "https://naverapihub.apigw.ntruss.com/search/v1/webkr"
WEB_RISK_PROVIDER = "Google Web Risk"
NAVER_PROVIDER = "NAVER API HUB"
WEB_RISK_THREAT_TYPES = (
    "SOCIAL_ENGINEERING",
    "MALWARE",
    "UNWANTED_SOFTWARE",
)
HTTP_TIMEOUT_SECONDS = 5.0


@dataclass(frozen=True)
class LookupTargets:
    urls: tuple[str, ...]
    phones: tuple[str, ...]


def _ordered_unique(values: list[str]) -> tuple[str, ...]:
    return tuple(dict.fromkeys(value for value in values if value))


def _normalize_url(value: str) -> str | None:
    candidate = value.strip().rstrip(TRAILING_URL_PUNCTUATION)
    if candidate.lower().startswith("www."):
        candidate = f"https://{candidate}"

    parsed = urlsplit(candidate)
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname:
        return None
    if parsed.username or parsed.password:
        return None
    return candidate


def _normalize_phone(value: str) -> str | None:
    digits = re.sub(r"\D", "", value)
    if digits.startswith("82") and len(digits) in {10, 11}:
        digits = f"0{digits[2:]}"

    if digits.startswith("02"):
        valid = len(digits) in {9, 10}
    else:
        valid = len(digits) in {10, 11} and digits.startswith("0")
    return digits if valid else None


def extract_lookup_targets(
    additional_info: dict[str, str],
    ocr_text: str = "",
) -> LookupTargets:
    """Extract URL and phone candidates without making network calls."""

    source_text = "\n".join([*additional_info.values(), ocr_text])
    urls = [
        normalized
        for match in URL_PATTERN.findall(source_text)
        if (normalized := _normalize_url(match))
    ]
    phones = [
        normalized
        for match in PHONE_PATTERN.findall(source_text)
        if (normalized := _normalize_phone(match))
    ]
    return LookupTargets(
        urls=_ordered_unique(urls),
        phones=_ordered_unique(phones),
    )


def mask_phone_for_display(value: str) -> str:
    digits = _normalize_phone(value) or re.sub(r"\D", "", value)
    if digits.startswith("02") and len(digits) >= 6:
        middle = "*" * max(1, len(digits) - 6)
        return f"02-{middle}-{digits[-4:]}"
    if len(digits) >= 7:
        middle = "*" * max(1, len(digits) - 7)
        return f"{digits[:3]}-{middle}-{digits[-4:]}"
    return "전화번호 일부"


def mask_url_for_display(value: str) -> str:
    parsed = urlsplit(value)
    if not parsed.hostname:
        return "링크 주소"
    host = parsed.hostname
    if parsed.port:
        host = f"{host}:{parsed.port}"
    suffix = "/…" if parsed.path or parsed.query or parsed.fragment else ""
    return f"{parsed.scheme}://{host}{suffix}"


def _clean_search_text(value: object) -> str:
    text = html.unescape(str(value or ""))
    return re.sub(r"<[^>]+>", "", text).strip()


def _format_phone_for_search(phone: str) -> str:
    if phone.startswith("02"):
        return f"02-{phone[2:-4]}-{phone[-4:]}"
    return f"{phone[:3]}-{phone[3:-4]}-{phone[-4:]}"


def _mask_phone_mentions(text: str, phone: str) -> str:
    masked = mask_phone_for_display(phone)
    masked_text = text
    for variant in (phone, _format_phone_for_search(phone)):
        masked_text = masked_text.replace(variant, masked)
    return masked_text


def _unavailable_url(value: str) -> ExternalURLResult:
    return ExternalURLResult(
        display_value=mask_url_for_display(value),
        status="unavailable",
        provider=WEB_RISK_PROVIDER,
    )


def _unavailable_phone(value: str) -> ExternalPhoneResult:
    return ExternalPhoneResult(
        display_value=mask_phone_for_display(value),
        status="unavailable",
        provider=NAVER_PROVIDER,
    )


def _lookup_url(
    url: str,
    api_key: str,
    client: object,
) -> ExternalURLResult:
    display_value = mask_url_for_display(url)
    try:
        response = client.get(  # type: ignore[attr-defined]
            WEB_RISK_ENDPOINT,
            params=[
                ("uri", url),
                ("key", api_key),
                *[("threatTypes", threat_type) for threat_type in WEB_RISK_THREAT_TYPES],
            ],
        )
        if response.status_code != 200:  # type: ignore[attr-defined]
            return ExternalURLResult(
                display_value=display_value,
                status="unavailable",
                provider=WEB_RISK_PROVIDER,
            )
        payload = response.json()  # type: ignore[attr-defined]
        threat = payload.get("threat") or {}
        threat_types = [
            str(value)
            for value in threat.get("threatTypes", [])
            if str(value)
        ]
        return ExternalURLResult(
            display_value=display_value,
            status="detected" if threat_types else "not_detected",
            threat_types=threat_types,
            provider=WEB_RISK_PROVIDER,
        )
    except Exception:
        return _unavailable_url(url)


def _lookup_phone(
    phone: str,
    client_id: str,
    client_secret: str,
    client: object,
) -> ExternalPhoneResult:
    display_value = mask_phone_for_display(phone)
    try:
        response = client.get(  # type: ignore[attr-defined]
            NAVER_ENDPOINT,
            params={
                "query": f'"{phone}" 사기 스팸 보이스피싱',
                "display": 3,
                "start": 1,
                "format": "json",
            },
            headers={
                "X-NCP-APIGW-API-KEY-ID": client_id,
                "X-NCP-APIGW-API-KEY": client_secret,
            },
        )
        if response.status_code != 200:  # type: ignore[attr-defined]
            return _unavailable_phone(phone)
        payload = response.json()  # type: ignore[attr-defined]
        raw_items = payload.get("items") or []
        items: list[ExternalPhoneItem] = []
        for item in raw_items[:3]:
            link = str(item.get("link", ""))
            parsed_link = urlsplit(link)
            if parsed_link.scheme not in {"http", "https"} or not parsed_link.hostname:
                continue
            items.append(
                ExternalPhoneItem(
                    title=_mask_phone_mentions(_clean_search_text(item.get("title")), phone),
                    link=link,
                    description=_mask_phone_mentions(
                        _clean_search_text(item.get("description")),
                        phone,
                    ),
                )
            )
        total = payload.get("total")
        if not isinstance(total, int):
            total = len(items)
        return ExternalPhoneResult(
            display_value=display_value,
            status="mentions_found" if total > 0 else "no_public_mentions",
            total=max(0, total),
            items=items,
            provider=NAVER_PROVIDER,
        )
    except Exception:
        return _unavailable_phone(phone)


def lookup_external_targets(
    request: AnalyzeRequest,
    *,
    raw_ocr_text: str = "",
    client: object | None = None,
) -> ExternalLookup:
    """Lookup extracted values only after explicit external-query consent."""

    if not request.external_lookup_consent:
        return ExternalLookup(consented=False)

    targets = extract_lookup_targets(
        request.additional_info,
        raw_ocr_text or request.ocr_text,
    )
    if not targets.urls and not targets.phones:
        return ExternalLookup(consented=True)

    web_risk_key = os.getenv("WEB_RISK_API_KEY", "").strip()
    naver_client_id = os.getenv("NAVER_API_HUB_CLIENT_ID", "").strip()
    naver_client_secret = os.getenv("NAVER_API_HUB_CLIENT_SECRET", "").strip()
    owns_client = client is None
    http_client = client or httpx.Client(timeout=HTTP_TIMEOUT_SECONDS)

    try:
        urls = [
            _lookup_url(url, web_risk_key, http_client)
            if web_risk_key
            else _unavailable_url(url)
            for url in targets.urls
        ]
        phones = [
            _lookup_phone(phone, naver_client_id, naver_client_secret, http_client)
            if naver_client_id and naver_client_secret
            else _unavailable_phone(phone)
            for phone in targets.phones
        ]
        return ExternalLookup(consented=True, urls=urls, phones=phones)
    finally:
        if owns_client:
            http_client.close()  # type: ignore[attr-defined]
