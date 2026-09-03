"""Conservative parsing of transfer facts from OCR text.

The parser intentionally returns review candidates instead of authoritative
facts.  A candidate groups values that appeared close to one another in the
same uploaded image so the user can compare one coherent transfer record with
the original screenshot before applying it to the report form.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from datetime import datetime


TRANSFER_TERMS = (
    "송금",
    "이체",
    "보냈",
    "출금",
    "입금",
    "받는 분",
    "받는분",
    "받는 사람",
    "수취인",
    "예금주",
)
RECIPIENT_TERMS = (
    "받는 분",
    "받는분",
    "받는 사람",
    "받는사람",
    "받는 분 통장표시",
    "받는분 통장표시",
    "수취인",
    "예금주",
    "상대방",
    "입금처",
    "입금자",
)
ACCOUNT_LABELS = (
    "받는 계좌",
    "받는계좌",
    "입금 계좌",
    "입금계좌",
    "입금처",
    "수취 계좌",
    "수취계좌",
    "상대방 계좌",
    "상대방계좌",
    "계좌 번호",
    "계좌번호",
)
INCOMING_ACCOUNT_LABELS = (
    "받는 계좌",
    "받는계좌",
    "입금 계좌",
    "입금계좌",
    "입금처",
    "수취 계좌",
    "수취계좌",
    "상대방 계좌",
    "상대방계좌",
)
OUTGOING_ACCOUNT_LABELS = (
    "출금 계좌",
    "출금계좌",
    "출금처",
    "보낸 계좌",
    "보낸계좌",
)
AMOUNT_LABELS = (
    "이체 금액",
    "이체금액",
    "송금 금액",
    "송금금액",
    "보낸 금액",
    "보낸금액",
    "거래 금액",
    "거래금액",
    "출금 금액",
    "출금금액",
    "결제 금액",
    "결제금액",
    "피해 금액",
    "피해금액",
)
BALANCE_TERMS = ("잔액", "잔고", "보유금액", "출금가능")
DATE_LABELS = ("이체 일시", "이체일시", "거래 일시", "거래일시", "송금 일시", "송금일시", "일시")

BANK_ALIASES: tuple[tuple[tuple[str, ...], str], ...] = (
    (("카카오뱅크",), "카카오뱅크"),
    (("토스뱅크",), "토스뱅크"),
    (("kb국민은행", "kb국민", "국민은행"), "KB국민은행"),
    (("신한은행", "신한"), "신한은행"),
    (("우리은행",), "우리은행"),
    (("하나은행", "keb하나"), "하나은행"),
    (("nh농협은행", "농협은행", "nh농협", "농협"), "NH농협은행"),
    (("ibk기업은행", "기업은행"), "IBK기업은행"),
    (("sc제일은행", "sc제일"), "SC제일은행"),
    (("한국씨티은행", "씨티은행"), "한국씨티은행"),
    (("케이뱅크", "k뱅크"), "케이뱅크"),
    (("새마을금고",), "새마을금고"),
    (("신협",), "신협"),
    (("우체국",), "우체국"),
    (("수협은행", "수협"), "Sh수협은행"),
    (("부산은행",), "BNK부산은행"),
    (("경남은행",), "BNK경남은행"),
    (("대구은행", "iM뱅크"), "iM뱅크"),
    (("광주은행",), "광주은행"),
    (("전북은행",), "전북은행"),
    (("제주은행",), "제주은행"),
    (("저축은행",), "저축은행"),
)

# Known operating brands are marked for high-confidence NAVER verification.
# Unknown business-shaped names remain reviewable because a business label
# alone does not prove that the receiving account is unrelated to the incident.
KNOWN_BRAND_NAMES = frozenset(
    {
        "배민",
        "배달의민족",
        "스타벅스",
        "카카오",
        "카카오페이",
        "네이버",
        "네이버페이",
        "토스",
        "쿠팡",
        "당근",
        "요기요",
        "땡겨요",
        "삼성",
        "애플",
        "구글",
        "올리브영",
        "이마트",
        "홈플러스",
        "롯데",
        "코스트코",
    }
)
BUSINESS_MARKERS = (
    "주식회사",
    "유한회사",
    "㈜",
    "법인",
    "스토어",
    "마켓",
    "상점",
    "카페",
    "지점",
)

PHONE_PATTERN = re.compile(
    r"(?<!\d)(?:01[016789]|070|02|0(?:3[1-3]|4[1-4]|5[1-5]|6[1-4]))[- .]?\d{3,4}[- .]?\d{4}(?!\d)"
)
ACCOUNT_PATTERN = re.compile(r"(?<!\d)\d{2,6}(?:[- ]\d{2,8}){1,3}(?!\d)")
COMPACT_ACCOUNT_PATTERN = re.compile(r"(?<!\d)\d{8,16}(?!\d)")
AMOUNT_PATTERN = re.compile(r"(?<!\d)(?:₩\s*)?\d{1,3}(?:,\d{3})+\s*원?|(?<!\d)\d{1,9}\s*원(?!\w)")
FULL_DATE_PATTERN = re.compile(
    r"(?P<year>20\d{2})\s*[년./-]\s*(?P<month>\d{1,2})\s*[월./-]\s*(?P<day>\d{1,2})\s*일?"
    r"(?:\s*(?P<ampm>오전|오후)?\s*(?P<hour>\d{1,2})\s*(?:시|:)\s*(?P<minute>\d{2})\s*분?)?"
)
PERSON_NAME_PATTERN = re.compile(r"^[가-힣]{2,4}$")
RECIPIENT_IDENTITY_PATTERN = re.compile(r"^[가-힣A-Za-z0-9㈜().&·\- ]{2,30}$")


@dataclass(frozen=True)
class Observation:
    line_index: int
    value: str
    confidence: float
    evidence: str
    kind: str | None = None


@dataclass(frozen=True)
class ParsedTransferCandidate:
    id: str
    source_filename: str
    bank: str | None
    account: str | None
    amount: str | None
    occurred_at: str | None
    counterparty: str | None
    counterparty_kind: str | None
    evidence_lines: tuple[str, ...]
    confidence: float


def _normalized_lines(text: str) -> list[str]:
    return [re.sub(r"\s+", " ", line).strip() for line in text.splitlines() if line.strip()]


def _has_any(text: str, terms: tuple[str, ...]) -> bool:
    folded = text.casefold()
    return any(term.casefold() in folded for term in terms)


def _nearby(lines: list[str], index: int, distance: int = 2) -> str:
    start = max(0, index - distance)
    end = min(len(lines), index + distance + 1)
    return " ".join(lines[start:end])


def _normalize_account(value: str) -> str:
    return re.sub(r"\s+", "-", value.strip())


def _normalize_amount(value: str) -> str | None:
    digits = re.sub(r"\D", "", value)
    if not digits:
        return None
    amount = int(digits)
    if amount <= 0:
        return None
    return f"{amount:,}원"


def _normalize_datetime(match: re.Match[str]) -> str | None:
    try:
        year = int(match.group("year"))
        month = int(match.group("month"))
        day = int(match.group("day"))
        hour = int(match.group("hour") or 0)
        minute = int(match.group("minute") or 0)
        if match.group("ampm") == "오후" and hour < 12:
            hour += 12
        elif match.group("ampm") == "오전" and hour == 12:
            hour = 0
        value = datetime(year, month, day, hour, minute)
    except (TypeError, ValueError):
        return None
    return value.strftime("%Y-%m-%dT%H:%M")


def _recipient_identity(value: str) -> tuple[str, str] | None:
    candidate = re.sub(r"\s+", " ", value).strip("-_ :：()[]{}")
    normalized = candidate.replace(" ", "")
    folded = normalized.casefold()
    if not RECIPIENT_IDENTITY_PATTERN.fullmatch(candidate):
        return None
    if any(brand.casefold() in folded for brand in KNOWN_BRAND_NAMES):
        return candidate, "known_business"
    if any(alias.casefold() in folded for aliases, _ in BANK_ALIASES for alias in aliases):
        return None
    if any(term in normalized for term in ("계좌", "금액", "송금", "이체", "결제", "완료")):
        return None

    personal_shape = PERSON_NAME_PATTERN.fullmatch(normalized.rstrip("님"))
    if personal_shape and not any(marker in normalized for marker in BUSINESS_MARKERS):
        return normalized.rstrip("님"), "person"
    if any(marker in normalized for marker in BUSINESS_MARKERS) or len(normalized) >= 5:
        return candidate, "unverified_business"
    return None


def _recipient_observations(lines: list[str]) -> list[Observation]:
    observations: list[Observation] = []
    label_pattern = re.compile(
        r"(?:받는\s*분\s*통장표시|받는\s*사람|받는\s*분|수취인|예금주|상대방|입금처|입금자)"
        r"\s*[:：]?\s*(.*)$"
    )
    for index, line in enumerate(lines):
        match = label_pattern.search(line)
        if not match:
            continue
        raw_value = match.group(1).strip()
        candidates = [raw_value]
        if not raw_value and index + 1 < len(lines):
            candidates.append(lines[index + 1])
        for raw_candidate in candidates:
            identity = _recipient_identity(raw_candidate)
            if identity:
                name, kind = identity
                confidence = 0.94 if kind == "person" else 0.82
                observations.append(Observation(index, name, confidence, line, kind))
                break
    return observations


def _bank_observations(lines: list[str]) -> list[Observation]:
    observations: list[Observation] = []
    for index, line in enumerate(lines):
        folded = line.casefold()
        for aliases, canonical in BANK_ALIASES:
            if any(alias.casefold() in folded for alias in aliases):
                observations.append(Observation(index, canonical, 0.92, line))
                break
    return observations


def _account_observations(lines: list[str]) -> list[Observation]:
    observations: list[Observation] = []
    for index, line in enumerate(lines):
        direction = _account_label_direction(lines, index)
        if direction == "outgoing":
            continue
        context = _nearby(lines, index)
        has_direct_label = _has_any(line, ACCOUNT_LABELS)
        has_recipient_context = _has_any(context, RECIPIENT_TERMS)
        if not has_direct_label and not has_recipient_context:
            continue
        matches = list(ACCOUNT_PATTERN.finditer(line))
        if not matches:
            matches = list(COMPACT_ACCOUNT_PATTERN.finditer(line))
        for match in matches:
            value = _normalize_account(match.group(0))
            digits = re.sub(r"\D", "", value)
            if not 8 <= len(digits) <= 16:
                continue
            if "원" in line or "잔액" in line or "잔고" in line:
                continue
            if PHONE_PATTERN.fullmatch(match.group(0)):
                continue
            if FULL_DATE_PATTERN.search(match.group(0)):
                continue
            observations.append(
                Observation(index, value, 0.97 if has_direct_label else 0.88, line)
            )
    return observations


def _account_label_direction(lines: list[str], index: int) -> str | None:
    """Identify whether an account-shaped line belongs to the recipient or sender.

    Banking apps often render labels on the line immediately before the value
    (for example, ``입금처`` followed by ``NH농협3120196343921``).  Looking at
    the nearest line avoids treating the user's own 출금처 account as the
    counterparty account when both are visible in one screenshot.
    """

    candidates = (index, index - 1, index + 1)
    for candidate_index in candidates:
        if not 0 <= candidate_index < len(lines):
            continue
        candidate = lines[candidate_index]
        if _has_any(candidate, OUTGOING_ACCOUNT_LABELS):
            return "outgoing"
        if _has_any(candidate, INCOMING_ACCOUNT_LABELS):
            return "incoming"
    return None


def _amount_observations(lines: list[str]) -> list[Observation]:
    observations: list[Observation] = []
    whole_text = " ".join(lines)
    has_transfer_context = _has_any(whole_text, TRANSFER_TERMS)
    for index, line in enumerate(lines):
        if _has_any(line, BALANCE_TERMS):
            continue
        previous = lines[index - 1] if index > 0 else ""
        has_label = _has_any(line, AMOUNT_LABELS)
        follows_label = _has_any(previous, AMOUNT_LABELS)
        for match in AMOUNT_PATTERN.finditer(line):
            raw_value = match.group(0)
            if not (has_label or follows_label or (has_transfer_context and ("원" in raw_value or "₩" in raw_value))):
                continue
            value = _normalize_amount(raw_value)
            if value:
                confidence = 0.97 if has_label else 0.93 if follows_label else 0.83
                observations.append(Observation(index, value, confidence, line))
    return observations


def _date_observations(lines: list[str]) -> list[Observation]:
    observations: list[Observation] = []
    for index, line in enumerate(lines):
        for match in FULL_DATE_PATTERN.finditer(line):
            value = _normalize_datetime(match)
            if value:
                confidence = 0.96 if _has_any(_nearby(lines, index, 1), DATE_LABELS) else 0.86
                observations.append(Observation(index, value, confidence, line))
    return observations


def _nearest(observations: list[Observation], anchor: int, max_distance: int = 6) -> Observation | None:
    nearby = [item for item in observations if abs(item.line_index - anchor) <= max_distance]
    if not nearby:
        return None
    return min(nearby, key=lambda item: (abs(item.line_index - anchor), -item.confidence))


def _candidate_id(filename: str, values: tuple[str, ...]) -> str:
    digest = hashlib.sha256("\x1f".join((filename, *values)).encode("utf-8")).hexdigest()[:12]
    return f"transfer-{digest}"


def parse_transfer_candidates(text: str, filename: str) -> list[ParsedTransferCandidate]:
    """Return conservative, user-reviewable transfer candidates from one image."""

    lines = _normalized_lines(text)
    if not lines or not _has_any(" ".join(lines), TRANSFER_TERMS):
        return []

    accounts = _account_observations(lines)
    amounts = _amount_observations(lines)
    dates = _date_observations(lines)
    banks = _bank_observations(lines)
    recipients = _recipient_observations(lines)
    anchors = accounts or amounts
    candidates: list[ParsedTransferCandidate] = []
    seen: set[tuple[str | None, ...]] = set()

    for anchor_item in anchors:
        anchor = anchor_item.line_index
        account = _nearest(accounts, anchor)
        amount = _nearest(amounts, anchor)
        occurred_at = _nearest(dates, anchor, 8)
        bank = _nearest(banks, anchor)
        nearby_recipients = [
            item for item in recipients
            if abs(item.line_index - anchor) <= 6
        ]
        counterparty_options = nearby_recipients or [None]
        for counterparty in counterparty_options:
            present = [item for item in (account, amount, occurred_at, bank, counterparty) if item]
            if len(present) < 2 or (account is None and amount is None):
                continue

            key = (
                bank.value if bank else None,
                account.value if account else None,
                amount.value if amount else None,
                occurred_at.value if occurred_at else None,
                counterparty.value if counterparty else None,
                counterparty.kind if counterparty else None,
            )
            if key in seen:
                continue
            seen.add(key)

            evidence_lines = tuple(
                dict.fromkeys(item.evidence for item in present if item.evidence)
            )
            confidence = round(sum(item.confidence for item in present) / len(present), 2)
            values = tuple(value for value in key if value)
            candidates.append(
                ParsedTransferCandidate(
                    id=_candidate_id(filename, values),
                    source_filename=filename,
                    bank=bank.value if bank else None,
                    account=account.value if account else None,
                    amount=amount.value if amount else None,
                    occurred_at=occurred_at.value if occurred_at else None,
                    counterparty=counterparty.value if counterparty else None,
                    counterparty_kind=counterparty.kind if counterparty else None,
                    evidence_lines=evidence_lines,
                    confidence=confidence,
                )
            )

    return sorted(candidates, key=lambda item: item.confidence, reverse=True)[:5]
