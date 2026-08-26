from __future__ import annotations

import html
import os
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from typing import Callable, Literal
from urllib.parse import urlsplit

import httpx
from dotenv import load_dotenv

from app.schemas import ExternalCheck, ExternalCheckReference
from app.services.ocr import normalize_phone_candidate, normalize_url_candidate


ROOT_ENV_PATH = Path(__file__).resolve().parents[3] / ".env"
WEB_RISK_ENDPOINT = "https://webrisk.googleapis.com/v1/uris:search"
NAVER_WEB_SEARCH_ENDPOINT = "https://naverapihub.apigw.ntruss.com/search/v1/webkr"
EXTERNAL_LOOKUP_TIMEOUT_SECONDS = 4.0
MAX_EXTERNAL_TARGETS_PER_KIND = 3
HTML_TAG_PATTERN = re.compile(r"<[^>]+>")
SCAM_CONTEXT_KEYWORDS = (
    "사기",
    "보이스피싱",
    "스미싱",
    "피싱",
    "사칭",
    "피해",
    "신고",
    "먹튀",
    "미배송",
    "연락두절",
    "원금보장",
    "안전계좌",
)


def _now_iso() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _clean_search_text(value: object) -> str:
    return html.unescape(HTML_TAG_PATTERN.sub("", str(value))).strip()[:180]


def _phone_target_label(value: str) -> str:
    digits = re.sub(r"\D", "", value)
    return f"전화번호 끝 {digits[-4:]}" if len(digits) >= 4 else "입력한 전화번호"


def _url_target_label(value: str) -> str:
    try:
        host = (urlsplit(value).hostname or "").lower()
    except ValueError:
        host = ""
    return host or "입력한 URL"


def _unavailable_check(
    *,
    kind: str,
    target_label: str,
    provider: str,
    target_source: Literal["direct_input", "ocr"] = "direct_input",
) -> ExternalCheck:
    return ExternalCheck(
        kind=kind,
        target_label=target_label,
        status="unavailable",
        title="외부 조회를 완료하지 못했어요",
        description="조회 실패를 안전하다는 뜻으로 해석하지 말고 공식 기관에서 직접 확인하세요.",
        provider=provider,
        checked_at=_now_iso(),
        target_source=target_source,
    )


def _normalized_targets(
    direct_value: str,
    ocr_values: list[str],
    normalize: Callable[[str], str | None],
) -> list[tuple[str, Literal["direct_input", "ocr"]]]:
    targets: list[tuple[str, Literal["direct_input", "ocr"]]] = []
    seen: set[str] = set()
    values: list[tuple[str, Literal["direct_input", "ocr"]]] = [
        (direct_value, "direct_input"),
        *((value, "ocr") for value in ocr_values),
    ]
    for value, source in values:
        normalized = normalize(value)
        if not normalized or normalized in seen:
            continue
        seen.add(normalized)
        targets.append((normalized, source))
        if len(targets) >= MAX_EXTERNAL_TARGETS_PER_KIND:
            break
    return targets


class ExternalCheckClient:
    """Optional, fail-closed lookups for user-provided URLs and phone numbers."""

    def __init__(
        self,
        *,
        web_risk_api_key: str | None = None,
        naver_client_id: str | None = None,
        naver_client_secret: str | None = None,
        http_client: httpx.Client | None = None,
    ) -> None:
        load_dotenv(ROOT_ENV_PATH, override=False)
        self.web_risk_api_key = web_risk_api_key or os.getenv("WEB_RISK_API_KEY", "")
        self.naver_client_id = naver_client_id or os.getenv("NAVER_API_HUB_CLIENT_ID", "")
        self.naver_client_secret = naver_client_secret or os.getenv("NAVER_API_HUB_CLIENT_SECRET", "")
        self.http_client = http_client

    def check(
        self,
        additional_info: dict[str, str],
        *,
        ocr_urls: list[str] | None = None,
        ocr_phones: list[str] | None = None,
    ) -> list[ExternalCheck]:
        url_targets = _normalized_targets(
            additional_info.get("url", ""),
            ocr_urls or [],
            normalize_url_candidate,
        )
        phone_targets = _normalized_targets(
            additional_info.get("phone", ""),
            ocr_phones or [],
            normalize_phone_candidate,
        )
        tasks: list[tuple[str, str, Literal["direct_input", "ocr"]]] = [
            *(("url", value, source) for value, source in url_targets),
            *(("phone", value, source) for value, source in phone_targets),
        ]
        if not tasks:
            return []

        def run(task: tuple[str, str, Literal["direct_input", "ocr"]]) -> ExternalCheck:
            kind, value, source = task
            return (
                self.check_url(value, target_source=source)
                if kind == "url"
                else self.check_phone_mentions(value, target_source=source)
            )

        with ThreadPoolExecutor(max_workers=min(len(tasks), 6)) as executor:
            return list(executor.map(run, tasks))

    def _get(self, url: str, **kwargs: object) -> httpx.Response:
        if self.http_client is not None:
            return self.http_client.get(url, **kwargs)
        with httpx.Client(timeout=EXTERNAL_LOOKUP_TIMEOUT_SECONDS) as client:
            return client.get(url, **kwargs)

    def check_url(
        self,
        raw_url: str,
        *,
        target_source: Literal["direct_input", "ocr"] = "direct_input",
    ) -> ExternalCheck:
        normalized_url = normalize_url_candidate(raw_url)
        target_label = _url_target_label(normalized_url or raw_url)
        if normalized_url is None:
            return ExternalCheck(
                kind="url_reputation",
                target_label=target_label,
                status="unavailable",
                title="URL 형식을 확인할 수 없어요",
                description="http:// 또는 https://로 시작하는 전체 주소인지 확인하세요.",
                provider="Google Web Risk",
                checked_at=_now_iso(),
                target_source=target_source,
            )
        if not self.web_risk_api_key:
            return _unavailable_check(
                kind="url_reputation",
                target_label=target_label,
                provider="Google Web Risk",
                target_source=target_source,
            )

        try:
            response = self._get(
                WEB_RISK_ENDPOINT,
                params=[
                    ("uri", normalized_url),
                    ("threatTypes", "MALWARE"),
                    ("threatTypes", "SOCIAL_ENGINEERING"),
                    ("threatTypes", "UNWANTED_SOFTWARE"),
                    ("key", self.web_risk_api_key),
                ],
            )
            response.raise_for_status()
            threat_types = response.json().get("threat", {}).get("threatTypes", [])
        except (httpx.HTTPError, TypeError, ValueError):
            return _unavailable_check(
                kind="url_reputation",
                target_label=target_label,
                provider="Google Web Risk",
                target_source=target_source,
            )

        if threat_types:
            readable = ", ".join(str(item) for item in threat_types)
            return ExternalCheck(
                kind="url_reputation",
                target_label=target_label,
                status="dangerous",
                title="위험 URL 목록에서 일치했어요",
                description=f"Google Web Risk에서 {readable} 유형으로 확인했습니다. 링크를 다시 열지 마세요.",
                provider="Google Web Risk",
                checked_at=_now_iso(),
                target_source=target_source,
                references=[ExternalCheckReference(title="Google Web Risk 조회 기준", domain="cloud.google.com")],
            )

        return ExternalCheck(
            kind="url_reputation",
            target_label=target_label,
            status="not_flagged",
            title="현재 위험 목록에서는 일치하지 않았어요",
            description="미탐지는 안전 판정이 아닙니다. 새 주소나 표적형 사기는 목록에 없을 수 있으므로 공식 기관에서 다시 확인하세요.",
            provider="Google Web Risk",
            checked_at=_now_iso(),
            target_source=target_source,
            references=[ExternalCheckReference(title="Google Web Risk 조회 기준", domain="cloud.google.com")],
        )

    def check_phone_mentions(
        self,
        raw_phone: str,
        *,
        target_source: Literal["direct_input", "ocr"] = "direct_input",
    ) -> ExternalCheck:
        normalized_phone = normalize_phone_candidate(raw_phone)
        target_label = _phone_target_label(normalized_phone or raw_phone)
        if not self.naver_client_id or not self.naver_client_secret:
            return _unavailable_check(
                kind="phone_mentions",
                target_label=target_label,
                provider="NAVER 검색 API",
                target_source=target_source,
            )

        if normalized_phone is None:
            return ExternalCheck(
                kind="phone_mentions",
                target_label=target_label,
                status="unavailable",
                title="전화번호 형식을 확인할 수 없어요",
                description="지역번호를 포함한 전체 전화번호인지 확인하세요.",
                provider="NAVER 검색 API",
                checked_at=_now_iso(),
                target_source=target_source,
            )

        try:
            response = self._get(
                NAVER_WEB_SEARCH_ENDPOINT,
                params={"query": f'"{normalized_phone}"', "display": 3, "start": 1, "format": "json"},
                headers={
                    "X-NCP-APIGW-API-KEY-ID": self.naver_client_id,
                    "X-NCP-APIGW-API-KEY": self.naver_client_secret,
                },
            )
            response.raise_for_status()
            payload = response.json()
            items = payload.get("items", [])
            total = int(payload.get("total", 0))
        except (httpx.HTTPError, TypeError, ValueError):
            return _unavailable_check(
                kind="phone_mentions",
                target_label=target_label,
                provider="NAVER 검색 API",
                target_source=target_source,
            )

        references: list[ExternalCheckReference] = []
        context_texts: list[str] = []
        for item in items if isinstance(items, list) else []:
            if not isinstance(item, dict):
                continue
            link = str(item.get("link", ""))
            domain = (urlsplit(link).hostname or "").lower() if link else ""
            title = _clean_search_text(item.get("title", ""))
            description = _clean_search_text(item.get("description", ""))
            context_texts.extend((title, description))
            if title and domain:
                references.append(ExternalCheckReference(title=title, domain=domain))

        if total > 0:
            combined_context = " ".join(context_texts).casefold()
            matched_keywords = [
                keyword
                for keyword in SCAM_CONTEXT_KEYWORDS
                if keyword.casefold() in combined_context
            ]
            if matched_keywords:
                return ExternalCheck(
                    kind="phone_mentions",
                    target_label=target_label,
                    status="suspicious_mentions",
                    title="공개 문서에서 사기 관련 문맥을 찾았어요",
                    description=(
                        "검색 문서의 제목·요약에 사기 관련 표현이 있어 보조 위험 신호로 반영했습니다. "
                        "게시물 내용은 오탐이나 동일 번호 오기일 수 있으므로 사기 확정으로 사용하지 마세요."
                    ),
                    provider="NAVER 검색 API",
                    checked_at=_now_iso(),
                    target_source=target_source,
                    matched_keywords=matched_keywords,
                    references=references,
                )
            return ExternalCheck(
                kind="phone_mentions",
                target_label=target_label,
                status="mentions_found",
                title=f"공개 웹 문서 {total}건에서 번호 언급을 찾았어요",
                description="검색 언급은 공식번호 인증이나 사기 판정이 아닙니다. 기관 대표번호는 공식 홈페이지에서 직접 대조하세요.",
                provider="NAVER 검색 API",
                checked_at=_now_iso(),
                target_source=target_source,
                references=references,
            )

        return ExternalCheck(
            kind="phone_mentions",
            target_label=target_label,
            status="no_mentions",
            title="공개 웹 문서에서 번호 언급을 찾지 못했어요",
            description="검색 결과가 없다는 사실은 안전하다는 뜻이 아닙니다. 기관 대표번호는 공식 홈페이지에서 직접 확인하세요.",
            provider="NAVER 검색 API",
            checked_at=_now_iso(),
            target_source=target_source,
        )
