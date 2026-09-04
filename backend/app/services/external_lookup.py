from __future__ import annotations

import html
import json
import os
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

import httpx

from app.schemas import (
    AnalyzeRequest,
    ExternalLookup,
    ExternalPhoneItem,
    ExternalPhoneResult,
    ExternalURLResult,
    InstitutionContact,
    InstitutionPhone,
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
    r"|1[568]\d{2}[ -]?\d{4}"
    r")(?!\d)"
)
TRAILING_URL_PUNCTUATION = ".,!?;:)]}" + "'’”"
WEB_RISK_ENDPOINT = "https://webrisk.googleapis.com/v1/uris:search"
NAVER_ENDPOINT = "https://naverapihub.apigw.ntruss.com/search/v1/webkr"
WEB_RISK_PROVIDER = "Google Web Risk"
NAVER_PROVIDER = "NAVER API HUB"
THECALL_SOURCE_DOMAIN = "thecall.co.kr"
WEB_RISK_THREAT_TYPES = (
    "SOCIAL_ENGINEERING",
    "MALWARE",
    "UNWANTED_SOFTWARE",
)
HTTP_TIMEOUT_SECONDS = 5.0
TRUSTED_FINANCIAL_DOMAINS_PATH = Path(__file__).resolve().parents[2] / "data" / "trusted_financial_domains.json"
OFFICIAL_CUSTOMER_SERVICE_NUMBERS_PATH = (
    Path(__file__).resolve().parents[2] / "data" / "official_customer_service_numbers.json"
)


@dataclass(frozen=True)
class LookupTargets:
    urls: tuple[str, ...]
    phones: tuple[str, ...]


@dataclass(frozen=True)
class BusinessNameVerification:
    status: str
    provider: str = NAVER_PROVIDER


@dataclass(frozen=True)
class TrustedFinancialDomain:
    domain: str
    organizations: tuple[str, ...]
    phone_numbers: tuple[str, ...]


@dataclass(frozen=True)
class OfficialCustomerServiceNumber:
    number: str
    organization: str
    source_url: str


def _organization_key(value: str) -> str:
    normalized = re.sub(r"[\s().㈜·_\-]+", "", value).casefold()
    return re.sub(r"^(?:주식회사|유한회사)", "", normalized)


def _organization_matches(query: str, registered: str) -> bool:
    query_key = _organization_key(query)
    registered_key = _organization_key(registered)
    if not query_key or not registered_key:
        return False
    if query_key == registered_key or query_key in registered_key or registered_key in query_key:
        return True
    aliases = {
        "농협": "nh농협은행",
        "nh농협": "nh농협은행",
        "국민": "kb국민은행",
        "신한": "신한은행",
        "우리": "우리은행",
        "하나": "하나은행",
        "기업": "ibk기업은행",
    }
    return aliases.get(query_key, query_key) == registered_key


KNOWN_ORGANIZATION_DOMAINS: dict[str, tuple[str, ...]] = {
    "배민": ("baemin.com", "woowahan.com"),
    "배달의민족": ("baemin.com", "woowahan.com"),
    "우아한형제들": ("woowahan.com",),
    "스타벅스": ("starbucks.co.kr",),
    "스타벅스코리아": ("starbucks.co.kr",),
    "카카오": ("kakaocorp.com", "kakao.com"),
    "카카오페이": ("kakaopay.com",),
    "네이버": ("navercorp.com", "naver.com"),
    "네이버페이": ("naver.com",),
    "토스": ("toss.im",),
    "쿠팡": ("coupang.com",),
    "당근": ("daangn.com",),
    "요기요": ("yogiyo.co.kr",),
    "삼성": ("samsung.com",),
    "애플": ("apple.com",),
    "구글": ("google.com",),
    "올리브영": ("oliveyoung.co.kr",),
    "이마트": ("emart.com",),
    "홈플러스": ("homeplus.co.kr",),
    "롯데": ("lotte.co.kr",),
    "코스트코": ("costco.co.kr",),
}


def _is_valid_domain(value: str) -> bool:
    labels = value.split(".")
    return (
        len(labels) >= 2
        and all(
            label
            and len(label) <= 63
            and label[0].isalnum()
            and label[-1].isalnum()
            and all(character.isalnum() or character == "-" for character in label)
            for label in labels
        )
    )


@lru_cache(maxsize=1)
def _load_trusted_financial_domains() -> dict[str, tuple[TrustedFinancialDomain, ...]]:
    try:
        raw_records = json.loads(TRUSTED_FINANCIAL_DOMAINS_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}

    grouped: dict[str, list[TrustedFinancialDomain]] = {}
    for raw_record in raw_records:
        if not isinstance(raw_record, dict):
            continue
        domain = str(raw_record.get("domain", "")).strip().lower()
        organization = str(raw_record.get("organization", "")).strip()
        if domain and organization and _is_valid_domain(domain):
            phone_numbers = tuple(
                normalized
                for value in raw_record.get("phone_numbers", [])
                if isinstance(value, str) and (normalized := _normalize_phone(value))
            )
            grouped.setdefault(domain, []).append(
                TrustedFinancialDomain(
                    domain=domain,
                    organizations=(organization,),
                    phone_numbers=phone_numbers,
                )
            )
    return {
        domain: tuple(records)
        for domain, records in grouped.items()
    }


@lru_cache(maxsize=1)
def _load_official_customer_service_numbers() -> dict[str, OfficialCustomerServiceNumber]:
    try:
        raw_records = json.loads(OFFICIAL_CUSTOMER_SERVICE_NUMBERS_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}

    records: dict[str, OfficialCustomerServiceNumber] = {}
    for raw_record in raw_records:
        if not isinstance(raw_record, dict):
            continue
        number = _normalize_phone(str(raw_record.get("number", "")))
        organization = str(raw_record.get("organization", "")).strip()
        source_url = _normalize_url(str(raw_record.get("source_url", "")))
        if number and organization and source_url:
            records[number] = OfficialCustomerServiceNumber(
                number=number,
                organization=organization,
                source_url=source_url,
            )
    return records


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

    if len(digits) == 8 and digits.startswith(("15", "16", "18")):
        return digits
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
    if len(digits) == 8 and digits.startswith(("15", "16", "18")):
        return f"{digits[:4]}-****"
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
    if len(phone) == 8 and phone.startswith(("15", "16", "18")):
        return f"{phone[:4]}-{phone[4:]}"
    if phone.startswith("02"):
        return f"02-{phone[2:-4]}-{phone[-4:]}"
    return f"{phone[:3]}-{phone[3:-4]}-{phone[-4:]}"


def _mask_phone_mentions(text: str, phone: str) -> str:
    masked = mask_phone_for_display(phone)
    masked_text = text
    for variant in (phone, _format_phone_for_search(phone)):
        masked_text = masked_text.replace(variant, masked)
    return masked_text


def _clean_phone_search_title(title: str, phone: str) -> str:
    """Remove repeated phone-number text from a search-result title."""
    cleaned = _mask_phone_mentions(title, phone)
    cleaned = re.sub(r"\b(?:\d{3}-\*+-\d{4}|\d{4}-\*+)\b", " ", cleaned)
    cleaned = re.sub(r"(?:\s*[/|·]\s*)?(?:전화번호|번호)?\s*[-*]+\s*", " ", cleaned)
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip(" -|·")
    return cleaned or "전화번호 공개 검색 결과"


def _canonical_source_domain(value: str) -> str:
    """Normalize a result host for source-level deduplication."""
    return value.strip().lower().rstrip(".").removeprefix("www.")


THECALL_SIGNAL_LABELS = (
    ("보이스피싱", "보이스피싱 의심 번호"),
    ("스미싱", "스미싱 의심 번호"),
    ("사기", "사기 의심 번호"),
    ("스팸", "스팸 의심 번호"),
    ("광고", "광고성 번호"),
)
THECALL_TEMPLATE_PATTERN = re.compile(
    r"수신할\s*필요\s*없는\s*스팸\s*의심\s*전화번호라면.*?(?:남겨주세요|$)"
)
THECALL_METADATA_PATTERN = re.compile(
    r"(?:\d{4}\.\d{1,2}\.\d{1,2}\s+\d{1,2}:\d{2})"
    r"|(?:\b\d[\d,]*\s*조회\b)"
    r"|(?:인터넷전화|한눈보기|원글보기|삭제요청)"
    r"|(?:번호\s*(?:정보|상세\s*정보))"
)


def _summarize_thecall_result(title: str, description: str, phone: str) -> tuple[str, str]:
    """Keep only a useful public signal from TheCall's noisy snippets."""
    text = _mask_phone_mentions(f"{title}\n{description}", phone)
    text = re.sub(r"\b(?:\d{3}-\*+-\d{4}|\d{4}-\*+)\b", " ", text)
    text = THECALL_TEMPLATE_PATTERN.sub(" | ", text)
    text = THECALL_METADATA_PATTERN.sub(" | ", text)
    segments = [
        re.sub(r"\s+", " ", segment).strip(" /-|·;,.")
        for segment in re.split(r"[|\n.!?]+", text)
    ]
    segments = [segment for segment in segments if segment]

    for keyword, label in THECALL_SIGNAL_LABELS:
        for segment in segments:
            if keyword in segment:
                return label, segment

    return "더콜 번호 정보", "더콜에서 해당 번호와 관련된 공개 정보를 확인했어요."


def _contains_phone_mention(text: str, phone: str) -> bool:
    separator = r"[\s().-]*"
    pattern = separator.join(re.escape(digit) for digit in phone)
    return re.search(rf"(?<!\d){pattern}(?!\d)", text) is not None


def _matching_known_organization_domains(name: str) -> tuple[str, ...]:
    normalized = re.sub(r"[\s().㈜·_-]+", "", name).casefold()
    normalized = re.sub(r"^(?:주식회사|유한회사)", "", normalized)
    matches = [
        domain
        for organization, domains in KNOWN_ORGANIZATION_DOMAINS.items()
        if organization.casefold() == normalized
        for domain in domains
    ]
    return _ordered_unique(matches)


def verify_business_name_with_naver(
    name: str,
    *,
    client: object | None = None,
) -> BusinessNameVerification:
    """Confirm only strong official-domain matches; ambiguity remains reviewable."""

    client_id = os.getenv("NAVER_API_HUB_CLIENT_ID", "").strip()
    client_secret = os.getenv("NAVER_API_HUB_CLIENT_SECRET", "").strip()
    if not client_id or not client_secret:
        return BusinessNameVerification(status="unavailable")

    owns_client = client is None
    http_client = client or httpx.Client(timeout=HTTP_TIMEOUT_SECONDS)
    try:
        response = http_client.get(  # type: ignore[attr-defined]
            NAVER_ENDPOINT,
            params={
                "query": f'"{name}" 공식 홈페이지',
                "display": 10,
                "start": 1,
                "format": "json",
            },
            headers={
                "X-NCP-APIGW-API-KEY-ID": client_id,
                "X-NCP-APIGW-API-KEY": client_secret,
            },
        )
        if response.status_code != 200:  # type: ignore[attr-defined]
            return BusinessNameVerification(status="unavailable")

        expected_domains = _matching_known_organization_domains(name)
        for item in (response.json().get("items") or []):  # type: ignore[attr-defined]
            link = str(item.get("link", ""))
            host = (urlsplit(link).hostname or "").casefold()
            if any(host == domain or host.endswith(f".{domain}") for domain in expected_domains):
                return BusinessNameVerification(status="confirmed_official")
        return BusinessNameVerification(status="unverified")
    except Exception:
        return BusinessNameVerification(status="unavailable")
    finally:
        if owns_client:
            http_client.close()  # type: ignore[attr-defined]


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


def _trusted_organization_for_url(value: str) -> str | None:
    host = (urlsplit(value).hostname or "").lower()
    for domain, records in _load_trusted_financial_domains().items():
        if host == domain or host.endswith(f".{domain}"):
            organizations = {
                organization
                for record in records
                for organization in record.organizations
            }
            return next(iter(organizations)) if len(organizations) == 1 else "공식 금융기관 도메인"
    return None


@lru_cache(maxsize=1)
def _trusted_organization_for_phone(phone: str) -> OfficialCustomerServiceNumber | None:
    customer_service_number = _load_official_customer_service_numbers().get(phone)
    if customer_service_number:
        return customer_service_number
    for records in _load_trusted_financial_domains().values():
        for record in records:
            if phone in record.phone_numbers:
                organization = record.organizations[0]
                return OfficialCustomerServiceNumber(
                    number=phone,
                    organization=organization,
                    source_url="",
                )
    return None


def lookup_institution_contact(
    organization: str,
    *,
    allow_external: bool = True,
    client: object | None = None,
) -> InstitutionContact:
    """Find an institution contact from the reviewed registry, then NAVER.

    The local registry is preferred for known financial institutions. NAVER is
    used only as a fallback and its results are explicitly labelled as search
    candidates rather than an official confirmation.
    """

    requested = organization.strip()
    if not requested:
        return InstitutionContact(
            organization="",
            status="unavailable",
            provider=NAVER_PROVIDER,
            notice="금융회사명이 확인되지 않았어요.",
        )

    registered = [
        item
        for item in _load_official_customer_service_numbers().values()
        if _organization_matches(requested, item.organization)
    ]
    if registered:
        first = registered[0]
        phone_numbers = [
            InstitutionPhone(
                number=item.number,
                href=f"tel:{item.number}",
                source_url=item.source_url or None,
            )
            for item in dict((item.number, item) for item in registered).values()
        ]
        return InstitutionContact(
            organization=first.organization,
            status="official_registry",
            phone_numbers=phone_numbers,
            provider="공식 고객센터 목록",
            notice="검수된 공식 고객센터 목록에서 확인한 번호입니다. 발신번호의 진위와는 별개이므로 공식 번호로 직접 확인하세요.",
        )

    if not allow_external:
        return InstitutionContact(
            organization=requested,
            status="unavailable",
            provider=NAVER_PROVIDER,
            notice="외부 검색 동의 후 NAVER 검색으로 기관 연락처를 확인할 수 있어요.",
        )

    client_id = os.getenv("NAVER_API_HUB_CLIENT_ID", "").strip()
    client_secret = os.getenv("NAVER_API_HUB_CLIENT_SECRET", "").strip()
    if not client_id or not client_secret:
        return InstitutionContact(
            organization=requested,
            status="unavailable",
            provider=NAVER_PROVIDER,
            notice="NAVER API 설정을 확인하지 못했어요. 기관 공식 홈페이지에서 연락처를 직접 확인하세요.",
        )

    owns_client = client is None
    http_client = client or httpx.Client(timeout=HTTP_TIMEOUT_SECONDS)
    try:
        response = http_client.get(  # type: ignore[attr-defined]
            NAVER_ENDPOINT,
            params={
                "query": f'"{requested}" 고객센터 사고신고',
                "display": 10,
                "start": 1,
                "format": "json",
            },
            headers={
                "X-NCP-APIGW-API-KEY-ID": client_id,
                "X-NCP-APIGW-API-KEY": client_secret,
            },
        )
        if response.status_code != 200:  # type: ignore[attr-defined]
            raise httpx.HTTPStatusError("NAVER institution contact lookup failed", request=response.request, response=response)  # type: ignore[attr-defined]

        numbers: list[InstitutionPhone] = []
        for item in (response.json().get("items") or []):  # type: ignore[attr-defined]
            title = _clean_search_text(item.get("title"))
            description = _clean_search_text(item.get("description"))
            link = str(item.get("link", ""))
            for match in PHONE_PATTERN.findall(f"{title}\n{description}"):
                number = _normalize_phone(match)
                if not number or any(existing.number == number for existing in numbers):
                    continue
                numbers.append(
                    InstitutionPhone(
                        number=number,
                        href=f"tel:{number}",
                        source_url=link if link.startswith(("http://", "https://")) else None,
                    )
                )
                if len(numbers) >= 3:
                    break
            if len(numbers) >= 3:
                break

        if numbers:
            return InstitutionContact(
                organization=requested,
                status="naver_api",
                phone_numbers=numbers,
                provider=NAVER_PROVIDER,
                notice="NAVER 공개 검색에서 찾은 후보입니다. 번호를 공식 홈페이지와 대조한 뒤 연락하세요.",
            )
    except Exception:
        pass
    finally:
        if owns_client:
            http_client.close()  # type: ignore[attr-defined]

    return InstitutionContact(
        organization=requested,
        status="unavailable",
        provider=NAVER_PROVIDER,
        notice="기관 연락처를 확인하지 못했어요. 공식 홈페이지나 1394를 통해 직접 확인하세요.",
    )


def _search_phone_items(
    phone: str,
    query: str,
    client_id: str,
    client_secret: str,
    client: object,
) -> list[ExternalPhoneItem] | None:
    response = client.get(  # type: ignore[attr-defined]
        NAVER_ENDPOINT,
        params={
            "query": query,
            "display": 10,
            "start": 1,
            "format": "json",
        },
        headers={
            "X-NCP-APIGW-API-KEY-ID": client_id,
            "X-NCP-APIGW-API-KEY": client_secret,
        },
    )
    if response.status_code != 200:  # type: ignore[attr-defined]
        return None

    payload = response.json()  # type: ignore[attr-defined]
    items: list[ExternalPhoneItem] = []
    seen_source_domains: set[str] = set()
    for item in payload.get("items") or []:
        link = str(item.get("link", ""))
        parsed_link = urlsplit(link)
        if parsed_link.scheme not in {"http", "https"} or not parsed_link.hostname:
            continue
        title = _clean_search_text(item.get("title"))
        description = _clean_search_text(item.get("description"))
        if not _contains_phone_mention(f"{title}\n{description}", phone):
            continue
        source_domain = _canonical_source_domain(parsed_link.hostname)
        if not source_domain or source_domain in seen_source_domains:
            continue
        seen_source_domains.add(source_domain)
        cleaned_title = _clean_phone_search_title(title, phone)
        cleaned_description = _mask_phone_mentions(description, phone)
        if source_domain == THECALL_SOURCE_DOMAIN:
            cleaned_title, cleaned_description = _summarize_thecall_result(
                title,
                description,
                phone,
            )
        items.append(
            ExternalPhoneItem(
                title=cleaned_title,
                link=link,
                description=cleaned_description,
                source_domain=source_domain,
            )
        )
    return items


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
    search_phone = _format_phone_for_search(phone)
    try:
        official_number = _trusted_organization_for_phone(phone)
        if official_number:
            return ExternalPhoneResult(
                display_value=display_value,
                status="official_match",
                provider=(
                    "공식 고객센터 안내"
                    if official_number.source_url
                    else "금융감독원 FINE · 공식 등록번호"
                ),
                organization=official_number.organization,
                verification_url=official_number.source_url or None,
                verification_method="local_registry",
            )
        identity_items = _search_phone_items(
            phone,
            f'"{search_phone}"',
            client_id,
            client_secret,
            client,
        )
        if identity_items is None:
            return _unavailable_phone(phone)
        for item in identity_items:
            organization = _trusted_organization_for_url(item.link)
            if organization:
                return ExternalPhoneResult(
                    display_value=display_value,
                    status="official_match",
                    provider="NAVER API HUB · 공식 도메인 검증",
                    organization=organization,
                    verification_url=item.link,
                    verification_method="naver_official_domain",
                )

        risk_items = _search_phone_items(
            phone,
            f'"{search_phone}" 사기 스팸 보이스피싱',
            client_id,
            client_secret,
            client,
        )
        if risk_items is None:
            return _unavailable_phone(phone)
        return ExternalPhoneResult(
            display_value=display_value,
            status="mentions_found" if risk_items else "no_public_mentions",
            total=len(risk_items),
            items=risk_items[:3],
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
        phones = []
        for phone in targets.phones:
            if naver_client_id and naver_client_secret:
                phones.append(_lookup_phone(phone, naver_client_id, naver_client_secret, http_client))
            else:
                phones.append(_unavailable_phone(phone))
        return ExternalLookup(consented=True, urls=urls, phones=phones)
    finally:
        if owns_client:
            http_client.close()  # type: ignore[attr-defined]
