"""Evidence normalization shared by routing and report-draft generation.

The OCR engine remains deliberately small and conservative.  This layer gives
its output a stable shape, keeps provenance on every extracted value, and
merges repeated transfer screenshots before any downstream classifier sees
them.  Raw OCR is accepted only in memory; callers decide whether it can be
returned to the browser.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from typing import Iterable

from app.schemas import (
    AnalyzeRequest,
    CaseFactValue,
    CaseFacts,
    NormalizedConsumerTransaction,
    NormalizedEvidence,
    NormalizedMessage,
    NormalizedTransaction,
    TransferCandidate,
)
from app.services.evidence_parser import ParsedTransferCandidate, parse_transfer_candidates
from app.services.ocr import mask_sensitive_data
from app.services.phone_numbers import PHONE_PATTERN


@dataclass(frozen=True)
class RawEvidence:
    evidence_id: str
    filename: str
    text: str


URL_PATTERN = re.compile(r"https?://[^\s<>\]\[()]+", re.IGNORECASE)
DATE_PATTERN = re.compile(
    r"20\d{2}\s*[년./-]\s*\d{1,2}\s*[월./-]\s*\d{1,2}(?:\s*(?:오전|오후)?\s*\d{1,2}\s*(?:시|:)\s*\d{2}\s*분?)?"
)
ACCOUNT_PATTERN = re.compile(r"(?<!\d)\d{2,6}(?:[- ]\d{2,8}){1,3}(?!\d)")
AMOUNT_PATTERN = re.compile(r"(?<!\d)(?:₩\s*)?\d{1,3}(?:,\d{3})+\s*원?|(?<!\d)\d{1,9}\s*원(?!\w)")

TRANSFER_TERMS = ("송금", "이체", "출금", "입금", "받는 분", "수취인", "예금주")
CONSUMER_TERMS = (
    "환불",
    "반품",
    "취소",
    "배송",
    "미배송",
    "주문",
    "상품",
    "구매",
    "쇼핑몰",
    "판매자",
    "서비스",
    "계약",
    "결제",
    "구독",
    "예약",
    "여행",
    "숙박",
    "항공",
    "환급",
)
SECURITY_TERMS = (
    "해킹",
    "랜섬웨어",
    "악성코드",
    "악성 앱",
    "악성앱",
    "원격제어",
    "화면공유",
    "피싱사이트",
    "스미싱",
    "ddos",
    "침해사고",
    "계정이 해킹",
)
PRIVACY_TERMS = (
    "개인정보 유출",
    "개인정보침해",
    "개인정보 침해",
    "명의도용",
    "신분증",
    "주민등록번호",
    "운전면허증",
    "여권",
    "개인정보를 보냈",
    "개인정보를 입력",
)
SUSPECTED_ORGANIZATIONS = (
    "경찰",
    "검찰",
    "금융감독원",
    "은행",
    "카드사",
    "택배",
    "우체국",
    "법원",
    "공공기관",
    "통신사",
)


def _labeled_value(text: str, labels: tuple[str, ...]) -> str | None:
    label_pattern = "|".join(re.escape(label) for label in labels)
    pattern = rf"(?:{label_pattern})\s*[:：]?\s*([^\n,，]+)"
    match = re.search(pattern, text, re.IGNORECASE)
    if not match:
        return None
    value = match.group(1).strip(" -–—:：")
    return value or None


def evidence_id(filename: str, text: str) -> str:
    digest = hashlib.sha256(f"{filename}\x1f{text}".encode("utf-8")).hexdigest()[:12]
    return f"evidence-{digest}"


def classify_evidence_type(text: str) -> str:
    folded = text.casefold()
    if any(term.casefold() in folded for term in TRANSFER_TERMS) and (
        "원" in text or "계좌" in text or "금액" in text
    ):
        return "transfer"
    if any(term.casefold() in folded for term in SECURITY_TERMS):
        return "security_incident"
    if any(term.casefold() in folded for term in CONSUMER_TERMS):
        return "consumer_transaction"
    if URL_PATTERN.search(text):
        return "web_or_url"
    if any(term in text for term in ("통화", "수신", "발신", "부재중", "통화시간")):
        return "call_log"
    if any(term in text for term in ("문자", "메시지", "카카오톡", "대화", "보낸 사람")):
        return "message"
    return "other"


def _fact(
    source_id: str,
    raw_value: str,
    normalized_value: str | None = None,
    confidence: float = 0.8,
) -> CaseFactValue:
    return CaseFactValue(
        source_evidence_id=source_id,
        confidence=max(0, min(1, round(confidence, 2))),
        raw_value=raw_value.strip(),
        normalized_value=(normalized_value if normalized_value is not None else raw_value).strip(),
    )


def _dedupe_values(values: Iterable[CaseFactValue]) -> list[CaseFactValue]:
    selected: dict[str, CaseFactValue] = {}
    for item in values:
        key = item.normalized_value.casefold()
        if not key:
            continue
        previous = selected.get(key)
        if previous is None or item.confidence > previous.confidence:
            selected[key] = item
    return list(selected.values())


def _masked_context(raw_text: str) -> str:
    return mask_sensitive_data(raw_text)


def _raw_evidence_list(
    request: AnalyzeRequest,
    documents: Iterable[RawEvidence],
) -> list[RawEvidence]:
    result = list(documents)
    if result:
        return result
    text = "\n".join(
        part
        for part in (
            request.ocr_text,
            *request.additional_info.values(),
            *request.answer_notes.values(),
        )
        if isinstance(part, str) and part.strip()
    ).strip()
    if not text:
        return []
    return [RawEvidence("evidence-input-context", "사용자 입력", text)]


def _candidate_id_to_source(
    candidate: ParsedTransferCandidate | TransferCandidate,
    documents: list[RawEvidence],
) -> str:
    filename = candidate.source_filename
    for document in documents:
        if document.filename == filename:
            return document.evidence_id
    return evidence_id(filename, "")


def _candidate_key(candidate: ParsedTransferCandidate | TransferCandidate) -> tuple[str, ...]:
    return tuple(
        str(value or "").strip().casefold()
        for value in (
            candidate.bank,
            candidate.account,
            candidate.amount,
            candidate.occurred_at,
            candidate.counterparty,
        )
    )


def dedupe_transfer_candidates(
    candidates: Iterable[ParsedTransferCandidate | TransferCandidate],
) -> list[ParsedTransferCandidate | TransferCandidate]:
    """Merge exact OCR repeats while retaining the strongest candidate."""

    selected: dict[tuple[str, ...], ParsedTransferCandidate | TransferCandidate] = {}
    for candidate in candidates:
        key = _candidate_key(candidate)
        if not any(key):
            continue
        previous = selected.get(key)
        if previous is None or candidate.confidence > previous.confidence:
            selected[key] = candidate
    return list(selected.values())


def _values_from_answers(request: AnalyzeRequest, key: str) -> list[str]:
    value = request.answers.get(key)
    if isinstance(value, list):
        return [item for item in value if isinstance(item, str) and item.strip()]
    return [value] if isinstance(value, str) and value.strip() else []


def _label_for_answer(value: str) -> str:
    return value.replace("_", " ")


def build_case_facts(
    request: AnalyzeRequest,
    *,
    documents: Iterable[RawEvidence] = (),
    transfer_candidates: Iterable[ParsedTransferCandidate | TransferCandidate] = (),
) -> CaseFacts:
    evidence_documents = _raw_evidence_list(request, documents)
    normalized_evidence = [
        NormalizedEvidence(
            evidence_id=item.evidence_id,
            filename=item.filename,
            evidence_type=classify_evidence_type(item.text),
            text=_masked_context(item.text),
            confidence=0.85 if item.text.strip() else 0,
        )
        for item in evidence_documents
    ]
    all_text = "\n".join(item.text for item in evidence_documents)
    all_folded = all_text.casefold()

    dates: list[CaseFactValue] = []
    phones: list[CaseFactValue] = []
    urls: list[CaseFactValue] = []
    accounts: list[CaseFactValue] = []
    security: list[CaseFactValue] = []
    privacy: list[CaseFactValue] = []
    organizations: list[CaseFactValue] = []
    extracted: list[CaseFactValue] = []
    people: list[CaseFactValue] = []
    counterparties: list[CaseFactValue] = []
    messages: list[NormalizedMessage] = []
    consumer_transactions: list[NormalizedConsumerTransaction] = []
    transactions: list[NormalizedTransaction] = []

    for document in evidence_documents:
        source_id = document.evidence_id
        text = document.text
        folded = text.casefold()
        for match in DATE_PATTERN.finditer(text):
            dates.append(_fact(source_id, match.group(0), confidence=0.86))
        for match in PHONE_PATTERN.finditer(text):
            phones.append(_fact(source_id, match.group(0), re.sub(r"\D", "", match.group(0)), 0.9))
        for match in URL_PATTERN.finditer(text):
            url = match.group(0).rstrip(".,，。")
            urls.append(_fact(source_id, url, url.split("?", 1)[0], 0.92))
        for match in ACCOUNT_PATTERN.finditer(text):
            if any(term.casefold() in folded for term in TRANSFER_TERMS + ("계좌",)):
                accounts.append(_fact(source_id, match.group(0), re.sub(r"\s+", "-", match.group(0)), 0.7))
        for term in SECURITY_TERMS:
            if term.casefold() in folded:
                security.append(_fact(source_id, term, term, 0.86))
        for term in PRIVACY_TERMS:
            if term.casefold() in folded:
                privacy.append(_fact(source_id, term, term, 0.86))
        for organization in SUSPECTED_ORGANIZATIONS:
            if organization.casefold() in folded:
                organizations.append(_fact(source_id, organization, organization, 0.8))

        document_dates = list(DATE_PATTERN.finditer(text))
        document_phones = list(PHONE_PATTERN.finditer(text))
        document_date = (
            _fact(source_id, document_dates[0].group(0), confidence=0.86)
            if document_dates
            else None
        )
        document_phone = (
            _fact(source_id, document_phones[0].group(0), re.sub(r"\D", "", document_phones[0].group(0)), 0.9)
            if document_phones
            else None
        )

        if text.strip():
            is_message = classify_evidence_type(text) == "message" or any(
                term in text for term in ("문자", "메시지", "카카오톡", "대화", "보낸 사람", "발신자")
            )
            if is_message:
                content = _fact(source_id, text, _masked_context(text), 0.72)
                messages.append(
                    NormalizedMessage(
                        source_evidence_id=source_id,
                        sender=(
                            _fact(source_id, sender, sender, 0.72)
                            if (sender := _labeled_value(text, ("발신자", "보낸 사람", "보낸사람", "발신인")))
                            else None
                        ),
                        phone_number=document_phone,
                        occurred_at=document_date,
                        content=content,
                        urls=_dedupe_values(
                            _fact(source_id, item.group(0), item.group(0).split("?", 1)[0], 0.92)
                            for item in URL_PATTERN.finditer(text)
                        ),
                        account_numbers=_dedupe_values(
                            _fact(source_id, item.group(0), re.sub(r"\s+", "-", item.group(0)), 0.7)
                            for item in ACCOUNT_PATTERN.finditer(text)
                            if any(term.casefold() in folded for term in TRANSFER_TERMS + ("계좌",))
                        ),
                        confidence=0.72,
                    )
                )
            if classify_evidence_type(text) == "consumer_transaction":
                business = _labeled_value(text, ("업체명", "사업자명", "판매자", "쇼핑몰"))
                product = _labeled_value(text, ("상품명", "상품", "서비스명"))
                order_number = _labeled_value(text, ("주문번호", "주문 번호", "거래번호", "예약번호"))
                contract_details = _labeled_value(text, ("계약내용", "계약 내용", "구매내용", "구매 내용"))
                amount_match = next(iter(AMOUNT_PATTERN.finditer(text)), None)
                business_fact = _fact(source_id, business, business, 0.72) if business else None
                if business_fact:
                    counterparties.append(business_fact)
                consumer_transactions.append(
                    NormalizedConsumerTransaction(
                        source_evidence_id=source_id,
                        business=business_fact,
                        product_or_service=_fact(source_id, product, product, 0.72) if product else None,
                        occurred_at=document_date,
                        amount=_fact(source_id, amount_match.group(0), confidence=0.72) if amount_match else None,
                        order_number=_fact(source_id, order_number, order_number, 0.72) if order_number else None,
                        contract_details=_fact(source_id, contract_details, contract_details, 0.72) if contract_details else None,
                        dispute=_fact(source_id, next((term for term in CONSUMER_TERMS if term.casefold() in folded), "소비자 거래"), confidence=0.68),
                        confidence=0.68,
                    )
                )

        for label, value in (
            ("transfer", "송금·이체"),
            ("payment", "결제"),
            ("request", "금전 요구"),
        ):
            if value.casefold() in folded or label in folded:
                extracted.append(_fact(source_id, value, value, 0.68))

    candidate_list = list(dedupe_transfer_candidates(transfer_candidates))
    if not candidate_list:
        # `/api/analyze` can receive OCR text from a caller that already ran
        # the early OCR step. Reuse the same conservative parser so the
        # normalization layer remains useful on that path too.
        parsed_from_text: list[ParsedTransferCandidate] = []
        for document in evidence_documents:
            parsed_from_text.extend(parse_transfer_candidates(document.text, document.filename))
        candidate_list = list(dedupe_transfer_candidates(parsed_from_text))
    for candidate in candidate_list:
        source_id = _candidate_id_to_source(candidate, evidence_documents)
        occurred_at = _fact(source_id, candidate.occurred_at, candidate.occurred_at, candidate.confidence) if candidate.occurred_at else None
        amount = _fact(source_id, candidate.amount, candidate.amount, candidate.confidence) if candidate.amount else None
        bank = _fact(source_id, candidate.bank, candidate.bank, candidate.confidence) if candidate.bank else None
        account_value = _fact(source_id, candidate.account, candidate.account, candidate.confidence) if candidate.account else None
        counterparty_value = _fact(source_id, candidate.counterparty, candidate.counterparty, candidate.confidence) if candidate.counterparty else None
        if account_value:
            accounts.append(account_value)
        if counterparty_value:
            counterparties.append(counterparty_value)
            if candidate.counterparty_kind == "person":
                people.append(counterparty_value)
        if occurred_at:
            dates.append(occurred_at)
        transactions.append(
            NormalizedTransaction(
                source_evidence_id=source_id,
                transaction_type="transfer",
                occurred_at=occurred_at,
                amount=amount,
                receiving_financial_company=bank,
                counterparty=counterparty_value,
                account=account_value,
                status=_fact(source_id, "완료 후보", "review_required", candidate.confidence),
                confidence=candidate.confidence,
            )
        )

    # User answers are confirmed facts; OCR indicators are never promoted to
    # completed actions without an explicit answer.
    for key in ("financial_loss", "exposed_info", "requested_action", "digital_action", "app_action", "trade_status"):
        for value in _values_from_answers(request, key):
            extracted.append(_fact("user-answer", _label_for_answer(value), value, 1.0))

    if request.additional_info.get("description", "").strip():
        extracted.append(_fact("user-description", request.additional_info["description"], _masked_context(request.additional_info["description"]), 1.0))

    # Include strong semantic indicators from user-provided text even when the
    # OCR engine did not assign a document type.
    if any(term.casefold() in all_folded for term in SECURITY_TERMS):
        security.append(_fact("evidence-input-context", "사이버 침해·악성코드 관련 표현", "security_signal", 0.78))
    if any(term.casefold() in all_folded for term in PRIVACY_TERMS):
        privacy.append(_fact("evidence-input-context", "개인정보 관련 표현", "privacy_signal", 0.78))

    unknown_fields: list[str] = []
    if not dates:
        unknown_fields.append("incident_date")
    if not transactions and not any(term in all_folded for term in ("원", "금액", "결제")):
        unknown_fields.append("amount")
    if not counterparties:
        unknown_fields.append("counterparty")
    if not _values_from_answers(request, "financial_loss") and request.situation == "victimized":
        unknown_fields.append("confirmed_user_action")

    all_value_confidences = [
        item.confidence
        for group in (dates, phones, urls, accounts, security, privacy, organizations, extracted, counterparties)
        for item in group
    ] + [item.confidence for item in transactions + consumer_transactions + messages]
    overall_confidence = round(sum(all_value_confidences) / len(all_value_confidences), 2) if all_value_confidences else 0

    return CaseFacts(
        evidence=normalized_evidence,
        incident_dates=_dedupe_values(dates),
        people=_dedupe_values(people),
        counterparties=_dedupe_values(counterparties),
        phone_numbers=_dedupe_values(phones),
        urls=_dedupe_values(urls),
        bank_accounts=_dedupe_values(accounts),
        transactions=transactions,
        messages=messages,
        consumer_transactions=consumer_transactions,
        security_indicators=_dedupe_values(security),
        privacy_indicators=_dedupe_values(privacy),
        suspected_organizations=_dedupe_values(organizations),
        extracted_facts=_dedupe_values(extracted),
        unknown_fields=list(dict.fromkeys(unknown_fields)),
        confidence=overall_confidence,
    )


def masked_case_facts_context(case_facts: CaseFacts) -> str:
    """Serialize only masked values for optional model enrichment."""

    lines: list[str] = []
    for field_name in (
        "incident_dates",
        "phone_numbers",
        "urls",
        "bank_accounts",
        "security_indicators",
        "privacy_indicators",
        "suspected_organizations",
        "extracted_facts",
    ):
        values = getattr(case_facts, field_name)
        if values:
            masked = [mask_sensitive_data(item.normalized_value) for item in values]
            lines.append(f"{field_name}: {', '.join(masked)}")
    for transaction in case_facts.transactions:
        values = [
            transaction.amount.normalized_value if transaction.amount else "",
            transaction.occurred_at.normalized_value if transaction.occurred_at else "",
            transaction.receiving_financial_company.normalized_value if transaction.receiving_financial_company else "",
            transaction.counterparty.normalized_value if transaction.counterparty else "",
            transaction.account.normalized_value if transaction.account else "",
        ]
        lines.append("transaction: " + " | ".join(mask_sensitive_data(value) for value in values if value))
    for item in case_facts.evidence:
        if item.text:
            lines.append(f"evidence[{item.evidence_type}][{item.evidence_id}]: {mask_sensitive_data(item.text)[:1200]}")
    return "\n".join(lines)[:9000]


def case_fact_outline(case_facts: CaseFacts, raw_text: str = "") -> str:
    """Create a compact, local-only outline when AI refinement is unavailable.

    This deliberately uses normalized facts instead of echoing every OCR line.
    The browser can still compare the result with the original image, but
    status-bar labels and other screen chrome do not become report content.
    """

    lines: list[str] = []
    seen: set[str] = set()

    def value_text(value: CaseFactValue | None) -> str:
        if value is None:
            return ""
        return (value.raw_value or value.normalized_value).strip()

    def add(label: str, values: Iterable[str]) -> None:
        cleaned = []
        for value in values:
            normalized = re.sub(r"\s+", " ", value).strip(" ·")
            if normalized and normalized.casefold() not in seen:
                seen.add(normalized.casefold())
                cleaned.append(normalized)
        if cleaned:
            lines.append(f"- {label}: {' · '.join(cleaned)}")

    if case_facts.transactions:
        for transaction in case_facts.transactions:
            add("송금 시각", [value_text(transaction.occurred_at)])
            add("송금 금액", [value_text(transaction.amount)])
            add("송금 금융회사", [value_text(transaction.receiving_financial_company)])
            add("상대 계좌번호", [value_text(transaction.account)])
            add("수취인", [value_text(transaction.counterparty)])
    for evidence in case_facts.evidence:
        source_id = evidence.evidence_id
        if evidence.evidence_type == "call_log":
            phones = [value_text(item) for item in case_facts.phone_numbers if item.source_evidence_id == source_id]
            dates = [value_text(item) for item in case_facts.incident_dates if item.source_evidence_id == source_id]
            add("통화 기록", [" · ".join(value for value in (*phones[:4], *dates[:2]) if value)])
        elif evidence.evidence_type == "message":
            for message in (item for item in case_facts.messages if item.source_evidence_id == source_id):
                message_values = [
                    value_text(message.sender),
                    value_text(message.phone_number),
                    value_text(message.occurred_at),
                ]
                add("메시지", [" · ".join(value for value in message_values if value)])

    if not case_facts.transactions and not any(item.evidence_type in {"call_log", "message"} for item in case_facts.evidence):
        add("확인된 일시", [value_text(item) for item in case_facts.incident_dates[:4]])
        add("확인된 전화번호", [value_text(item) for item in case_facts.phone_numbers[:6]])
        add("상대방·발신자 후보", [value_text(item) for item in case_facts.counterparties[:6]])
        add("확인된 계좌번호", [value_text(item) for item in case_facts.bank_accounts[:4]])
        add("확인된 URL", [value_text(item) for item in case_facts.urls[:4]])
    elif not case_facts.transactions:
        add("확인된 전화번호", [value_text(item) for item in case_facts.phone_numbers[:6]])
        add("확인된 URL", [value_text(item) for item in case_facts.urls[:4]])

    add("침해 관련 정보", [value_text(item) for item in case_facts.security_indicators[:4]])
    add("개인정보 관련 정보", [value_text(item) for item in case_facts.privacy_indicators[:4]])

    if lines:
        return "\n".join(lines[:10])

    # A parser can miss a document type. Keep only lines containing a strong
    # fact marker as a last local fallback; never show the whole OCR dump.
    candidates = []
    for raw_line in raw_text.splitlines():
        line = re.sub(r"\s+", " ", raw_line).strip()
        if not line or len(line) > 160:
            continue
        if line.casefold() in {"5g", "69", "1o", "i", "v", "k"} or "단계·내용 확인" in line:
            continue
        if re.search(r"\d{2,}|https?://", line, re.IGNORECASE):
            candidates.append(line)
    unique = list(dict.fromkeys(candidates))[:6]
    if unique:
        return "\n".join(f"- 확인 필요: {line}" for line in unique)

    folded = raw_text.casefold()
    prompts = []
    if any(term in folded for term in ("전화번호", "발신번호", "통화", "부재중")):
        prompts.append("- 확인 필요: 상대방 전화번호·수신 시각")
    if any(term in folded for term in ("송금", "이체", "입금", "출금", "계좌")):
        prompts.append("- 확인 필요: 송금 여부·계좌번호·시각·금액")
    if any(term in folded for term in ("문자", "메시지", "카카오톡", "대화")):
        prompts.append("- 확인 필요: 메시지 발신자·시각·내용")
    if any(term in folded for term in ("개인정보", "유출", "침해")):
        prompts.append("- 확인 필요: 유출 주체·노출 정보·발생 시각")
    return "\n".join(prompts) or "- 이미지에서 확인된 핵심 정보가 없습니다. 원본을 확인하고 필요한 내용을 직접 입력해주세요."
