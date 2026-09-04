"""Conservative multi-label routing and institution-specific report drafts."""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

import httpx

from app.schemas import (
    AnalyzeRequest,
    CaseFacts,
    ExternalLookup,
    RouteDraft,
    RouteId,
    RouteRecommendation,
    RoutingAnalysis,
)
from app.services.case_facts import masked_case_facts_context
from app.services.llm_case_profile import (
    HTTP_TIMEOUT_SECONDS,
    LUNA_MODEL,
    OPENAI_RESPONSES_URL,
    response_output_text,
)


ROUTING_SOURCE_PATH = Path(__file__).resolve().parents[2] / "data" / "official_routing_sources.json"
SUPPORTED_ROUTE_IDS: tuple[RouteId, ...] = (
    "ECRM",
    "KISA_PRIVACY",
    "KISA_SECURITY",
    "KISA_CALLER_ID_SPOOFING",
    "KISA_SPAM",
    "VOICE_PHISHING_1394",
    "FINANCIAL_PAYMENT_STOP",
)

CONSUMER_TERMS = (
    "환불", "반품", "취소", "배송", "미배송", "주문", "상품", "구매",
    "쇼핑몰", "판매자", "서비스", "계약", "결제", "구독", "예약", "여행", "숙박", "항공",
)
PHISHING_TERMS = (
    "보이스피싱", "스미싱", "메신저피싱", "안전계좌", "기관사칭", "기관 사칭",
    "원격제어", "원격 지원", "앱 설치", "대출금 상환", "가족 납치", "인증번호 요구",
)
IMPERSONATION_TERMS = ("사칭", "사칭한", "사칭해", "기관이라고", "직원이라고")
MONEY_DEMAND_TERMS = ("송금하라고", "송금하라", "이체하라고", "입금하라고", "보내라고", "돈을 요구", "금전을 요구")
SPOOFING_TERMS = ("발신번호", "변작", "거짓표시", "번호도용", "번호 도용", "발신자 번호 조작")
SPAM_TERMS = ("불법스팸", "불법 스팸", "스팸", "광고문자", "광고 문자", "수신거부", "대량문자")
SECURITY_TERMS = (
    "해킹", "랜섬웨어", "악성코드", "악성 앱", "악성앱", "원격제어", "화면공유",
    "침해사고", "피싱사이트", "피싱 사이트", "ddos", "계정이 해킹",
)
PRIVACY_TERMS = (
    "개인정보 유출", "개인정보침해", "개인정보 침해", "명의도용", "신분증",
    "주민등록번호", "운전면허증", "여권", "개인정보를 보냈", "개인정보를 입력",
)
REQUEST_VALUES = {
    "transfer_or_withdrawal", "loan_repayment", "upfront_fee", "info_or_code", "app_or_remote",
}
LOSS_VALUES = {"transfer", "payment", "cash_or_asset"}
EXPOSURE_VALUES = {
    "contact_basic", "identity_document", "card_details", "account_number", "credentials", "verification_code",
}

INCIDENT_TYPE_LABELS = {
    "confirmed_transfer_loss": "확인된 송금 피해",
    "personal_information_exposure": "개인정보 노출",
    "credential_exposure": "인증·로그인 정보 노출",
    "identity_exposure": "신분증·명의정보 노출",
    "financial_loss": "금전 피해",
    "voice_phishing": "전기통신금융사기 의심",
    "security_incident": "사이버 침해·악성코드 의심",
    "caller_id_spoofing": "발신번호 거짓표시 의심",
    "spam": "불법스팸 의심",
}

ANSWER_LABELS = {
    "none": "없음",
    "unknown": "잘 모르겠음",
    "transfer": "계좌이체·송금",
    "payment": "카드·간편결제·소액결제",
    "cash_or_asset": "현금·상품권·가상자산 전달",
    "cash_delivered": "현금 전달",
    "voucher_sent": "상품권·쿠폰 전달",
    "crypto_transferred": "가상자산 송금",
    "contact_basic": "이름·연락처·주소",
    "identity_document": "신분증·운전면허증·여권 사진",
    "card_details": "카드번호·CVC",
    "account_number": "계좌번호",
    "credentials": "비밀번호·금융앱 로그인 정보",
    "verification_code": "인증번호·OTP·보안카드",
    "transfer_or_withdrawal": "송금·계좌이체·현금 인출",
    "loan_repayment": "대출금 상환",
    "upfront_fee": "공탁금·보증금·수수료·선입금",
    "info_or_code": "개인정보·인증번호 입력",
    "app_or_remote": "앱 설치·삭제·원격제어",
    "secrecy_or_isolation": "통화 유지·주변에 알리지 않기",
    "payment_sent": "거래 대금 송금",
    "seller_off_platform": "플랫폼 밖 결제 요구",
    "delivery_missing": "상품 미수령",
    "seller_disappeared": "상대방과 연락 두절",
}

UNKNOWN_FIELD_LABELS = {
    "incident_date": "발생 일시",
    "amount": "피해 금액",
    "counterparty": "상대방 정보",
    "confirmed_user_action": "실제 피해 여부",
}

CHANNEL_LABELS = {
    "message": "문자·메신저",
    "phone": "전화",
    "email": "이메일",
    "web_qr": "링크·QR·사이트",
    "app": "앱·원격제어",
    "social_trade": "중고거래·쇼핑몰",
    "other": "기타",
}


@dataclass(frozen=True)
class RouteSource:
    route_id: RouteId
    label: str
    description: str
    official_url: str | None
    source_url: str
    last_verified: str
    contact: str


def _load_sources() -> dict[RouteId, RouteSource]:
    raw = json.loads(ROUTING_SOURCE_PATH.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError("routing source registry must be an array")
    sources: dict[RouteId, RouteSource] = {}
    for item in raw:
        if not isinstance(item, dict):
            raise ValueError("invalid routing source")
        route_id = item.get("route_id")
        if route_id not in SUPPORTED_ROUTE_IDS or route_id in sources:
            raise ValueError("invalid or duplicate routing route")
        for field in ("label", "description", "source_url", "last_verified", "contact"):
            if not isinstance(item.get(field), str) or not item[field].strip():
                raise ValueError(f"invalid routing source field: {field}")
        for field in ("source_url", "official_url"):
            value = item.get(field)
            if value is not None and (not isinstance(value, str) or not value.startswith("https://")):
                raise ValueError(f"invalid routing source URL: {field}")
        sources[route_id] = RouteSource(
            route_id=route_id,
            label=item["label"].strip(),
            description=item["description"].strip(),
            official_url=item.get("official_url"),
            source_url=item["source_url"].strip(),
            last_verified=item["last_verified"].strip(),
            contact=item["contact"].strip(),
        )
    if set(sources) != set(SUPPORTED_ROUTE_IDS):
        raise ValueError("routing source registry is incomplete")
    return sources


ROUTE_SOURCES = _load_sources()


def _answers(request: AnalyzeRequest, key: str) -> set[str]:
    value = request.answers.get(key)
    values = value if isinstance(value, list) else [value]
    return {item for item in values if isinstance(item, str) and item}


def _text(request: AnalyzeRequest, facts: CaseFacts) -> str:
    evidence_text = "\n".join(item.text for item in facts.evidence)
    return "\n".join((request.ocr_text, evidence_text, *request.additional_info.values(), *request.answer_notes.values())).casefold()


def _has_any(text: str, terms: Iterable[str]) -> bool:
    return any(term.casefold() in text for term in terms)


def _user_incident_label(value: str) -> str:
    normalized = value.strip()
    if normalized in INCIDENT_TYPE_LABELS:
        return INCIDENT_TYPE_LABELS[normalized]
    # Internal model keys must never leak into the user-facing result. The
    # rule-based baseline remains the source of truth when a label is unknown.
    if re.fullmatch(r"[a-z0-9][a-z0-9_-]*", normalized.casefold()):
        return ""
    return normalized


def _user_unknown_field(value: str) -> str:
    normalized = value.strip()
    if normalized in UNKNOWN_FIELD_LABELS:
        return UNKNOWN_FIELD_LABELS[normalized]
    if re.fullmatch(r"[a-z0-9][a-z0-9_-]*", normalized.casefold()):
        return "추가 확인 정보"
    return normalized


def _actual_transfer(request: AnalyzeRequest, facts: CaseFacts) -> bool:
    return bool(facts.transactions) or bool(_answers(request, "financial_loss") & {"transfer"}) or (
        request.answers.get("transfer") == "네, 보냈어요"
    ) or "payment_sent" in _answers(request, "trade_status")


def _actual_payment(request: AnalyzeRequest, facts: CaseFacts) -> bool:
    return bool(_answers(request, "financial_loss") & {"payment"}) or "payment_sent" in _answers(request, "trade_status") or (
        bool(facts.transactions) and any("결제" in item.text for item in facts.evidence)
    )


def _display_value(value: Any) -> str:
    if value is None:
        return ""
    normalized = str(getattr(value, "raw_value", "") or getattr(value, "normalized_value", "")).strip()
    if not normalized:
        return ""
    confidence = float(getattr(value, "confidence", 1))
    return f"{normalized} (확인 필요)" if confidence < 0.75 else normalized


def _first_fact(values: list[Any]) -> str:
    return _display_value(values[0]) if values else ""


def _first_transaction(facts: CaseFacts):
    return facts.transactions[0] if facts.transactions else None


def _route(
    route_id: RouteId,
    *,
    applicable: bool,
    confidence: float,
    urgency: str,
    reasons: list[str],
    evidence_refs: list[str],
    missing_fields: list[str],
    recommended_actions: list[str],
    subtype: str | None = None,
) -> RouteRecommendation:
    source = ROUTE_SOURCES[route_id]
    return RouteRecommendation(
        route_id=route_id,
        label=source.label,
        applicable=applicable,
        confidence=round(max(0, min(1, confidence)), 2),
        urgency=urgency,
        reasons=list(dict.fromkeys(reasons)),
        evidence_refs=list(dict.fromkeys(evidence_refs)),
        missing_fields=list(dict.fromkeys(missing_fields)),
        recommended_actions=list(dict.fromkeys(recommended_actions)),
        official_url=source.official_url,
        source_url=source.source_url,
        contact=source.contact,
        subtype=subtype,
    )


def build_rule_routing(
    request: AnalyzeRequest,
    facts: CaseFacts,
    external_lookup: ExternalLookup,
) -> RoutingAnalysis:
    text = _text(request, facts)
    channels = set(request.channels or ([request.channel] if request.channel else []))
    loss_values = _answers(request, "financial_loss")
    requested_values = _answers(request, "requested_action")
    exposure_values = _answers(request, "exposed_info")
    trade_values = _answers(request, "trade_status")
    actual_transfer = _actual_transfer(request, facts)
    actual_payment = _actual_payment(request, facts)
    consumer_signal = bool(facts.consumer_transactions) or _has_any(text, CONSUMER_TERMS) or bool(trade_values & {"delivery_missing", "seller_disappeared"})
    organization_with_demand = bool(facts.suspected_organizations) and _has_any(
        text,
        IMPERSONATION_TERMS + MONEY_DEMAND_TERMS,
    )
    phishing_signal = (
        _has_any(text, PHISHING_TERMS)
        or bool(requested_values & REQUEST_VALUES)
        or organization_with_demand
    )
    security_signal = bool(facts.security_indicators) or _has_any(text, SECURITY_TERMS) or bool(
        _answers(request, "app_action") & {"installed", "permission_allowed", "remote_control", "security_app_deleted"}
    )
    privacy_signal = bool(facts.privacy_indicators) or _has_any(text, PRIVACY_TERMS) or bool(exposure_values & EXPOSURE_VALUES)
    spoofing_signal = _has_any(text, SPOOFING_TERMS) or bool(_answers(request, "caller_claim") & {"caller_id_spoofing", "spoofing"})
    spam_signal = _has_any(text, SPAM_TERMS)
    malicious_url = any(item.status == "detected" for item in external_lookup.urls)
    digital_context = bool(channels & {"message", "phone", "email", "web_qr", "app", "social_trade"}) or bool(facts.messages) or bool(facts.urls)
    pure_consumer_dispute = consumer_signal and not (
        phishing_signal or security_signal or privacy_signal or actual_transfer and not bool(trade_values & {"payment_sent"})
    )
    fraudulent_transfer_signal = actual_transfer and (
        phishing_signal
        or bool(trade_values & {"seller_disappeared"})
        or _has_any(text, ("사기", "사기이용", "속였", "미반환", "가로챘"))
    )
    criminal_signal = phishing_signal or security_signal or fraudulent_transfer_signal
    ecrm = criminal_signal and (request.situation == "victimized" or digital_context)
    voice_1394 = (
        phishing_signal
        and (digital_context or actual_transfer)
        and not pure_consumer_dispute
    ) or _has_any(text, ("보이스피싱", "스미싱", "메신저피싱", "안전계좌"))
    payment_stop = actual_transfer and voice_1394

    transfer = _first_transaction(facts)
    transfer_missing = []
    if transfer is None or transfer.occurred_at is None:
        transfer_missing.append("송금일시")
    if transfer is None or transfer.amount is None:
        transfer_missing.append("송금금액")
    if transfer is None or transfer.account is None:
        transfer_missing.append("사기이용 의심계좌")
    if transfer is None or transfer.receiving_financial_company is None:
        transfer_missing.append("거래 금융회사")

    incident_types: list[str] = []
    if voice_1394:
        incident_types.append("전기통신금융사기 의심")
    if security_signal:
        incident_types.append("사이버 침해·악성코드 의심")
    if spoofing_signal:
        incident_types.append("발신번호 거짓표시 의심")
    if spam_signal:
        incident_types.append("불법스팸 의심")
    if privacy_signal:
        incident_types.append("개인정보 침해·유출 가능성")
    if consumer_signal:
        incident_types.append("소비자 거래 분쟁 가능성")
    if ecrm and not incident_types:
        incident_types.append("온라인 형사피해 가능성")

    routes = [
        _route(
            "FINANCIAL_PAYMENT_STOP",
            applicable=payment_stop,
            confidence=0.96 if payment_stop and transfer and transfer.confidence >= 0.85 else 0.78 if payment_stop else 0,
            urgency="critical" if payment_stop else "low",
            reasons=[
                "송금 거래 후보와 전기통신금융사기 의심 신호가 함께 확인되었습니다.",
                "송금한 금융회사에 지급정지 가능 여부를 즉시 확인해야 합니다.",
            ] if payment_stop else [],
            evidence_refs=[transfer.source_evidence_id] if payment_stop and transfer else [],
            missing_fields=transfer_missing if payment_stop else [],
            recommended_actions=["송금한 금융회사에 즉시 지급정지를 요청하세요.", "진행 중이거나 긴급하면 112에도 신고하세요."] if payment_stop else [],
        ),
        _route(
            "VOICE_PHISHING_1394",
            applicable=voice_1394,
            confidence=0.92 if voice_1394 and _has_any(text, PHISHING_TERMS) else 0.76 if voice_1394 else 0,
            urgency="critical" if payment_stop else "high" if voice_1394 else "low",
            reasons=[
                "자료에서 기관 사칭·송금·앱 설치·의심 URL 등 전기통신금융사기 신호가 확인되었습니다.",
                "1394는 보이스피싱·스미싱 제보와 관계기관 연계 대응을 지원합니다.",
            ] if voice_1394 else [],
            evidence_refs=[item.evidence_id for item in facts.evidence if item.evidence_type in {"message", "transfer", "security_incident", "web_or_url"}][:4],
            missing_fields=[field for field, present in (
                ("의심 전화번호", bool(facts.phone_numbers)),
                ("접촉·송금 시각", bool(facts.incident_dates or transfer and transfer.occurred_at)),
                ("피해금액", bool(transfer and transfer.amount or loss_values)),
            ) if not present],
            recommended_actions=["1394에 보이스피싱·스미싱 의심 내용을 제보하세요.", "추가 송금·정보 입력·앱 설치를 중단하세요."] if voice_1394 else [],
        ),
        _route(
            "ECRM",
            applicable=ecrm,
            confidence=0.9 if ecrm and actual_transfer else 0.78 if ecrm else 0,
            urgency="high" if ecrm and request.situation == "victimized" else "normal" if ecrm else "low",
            reasons=[
                "온라인·디지털 경로에서 재산상 손실 또는 형사피해 정황이 확인되었습니다.",
                "ECRM은 해킹·사기·불법사이트 등 사이버상 형사처벌 대상 범죄를 접수합니다.",
            ] if ecrm else [],
            evidence_refs=[item.evidence_id for item in facts.evidence if item.evidence_type in {"message", "transfer", "security_incident", "consumer_transaction"}][:4],
            missing_fields=[field for field, present in (
                ("피해 일시", bool(facts.incident_dates)),
                ("피해 금액", bool(transfer and transfer.amount or loss_values)),
                ("상대방 정보", bool(facts.counterparties or facts.phone_numbers)),
            ) if not present],
            recommended_actions=["기존 ECRM 초안에서 사실관계를 확인하고 공식 신고 화면에 직접 제출하세요."] if ecrm else [],
        ),
        _route(
            "KISA_PRIVACY",
            applicable=privacy_signal,
            confidence=0.9 if facts.privacy_indicators else 0.76 if privacy_signal else 0,
            urgency="high" if privacy_signal and bool(exposure_values & {"identity_document", "credentials", "verification_code"}) else "normal" if privacy_signal else "low",
            reasons=["개인정보 유출·침해 또는 명의도용 우려를 나타내는 자료·답변이 확인되었습니다."] if privacy_signal else [],
            evidence_refs=[item.source_evidence_id for item in facts.privacy_indicators[:4]],
            missing_fields=["유출·침해 발생 주체", "노출된 정보 종류"] if privacy_signal and not exposure_values else [],
            recommended_actions=["KISA 개인정보침해 신고·상담에서 사실관계를 확인하세요.", "명의도용이 걱정되면 금융·통신 명의도용 예방 절차도 확인하세요."] if privacy_signal else [],
            subtype="privacy",
        ),
        _route(
            "KISA_SECURITY",
            applicable=security_signal or malicious_url,
            confidence=0.92 if facts.security_indicators else 0.8 if security_signal or malicious_url else 0,
            urgency="high" if security_signal and _has_any(text, ("랜섬웨어", "해킹", "원격제어")) else "normal" if security_signal or malicious_url else "low",
            reasons=["해킹·랜섬웨어·악성 앱·피싱사이트 등 인터넷 침해사고 신호가 확인되었습니다."] if security_signal or malicious_url else [],
            evidence_refs=[item.source_evidence_id for item in facts.security_indicators[:4]] + [item.source_evidence_id for item in facts.urls[:2] if malicious_url],
            missing_fields=["침해 발생 시각", "현재 기기·계정 상태"] if security_signal and not facts.incident_dates else [],
            recommended_actions=["추가 링크·앱 실행을 멈추고 안전한 기기에서 118 또는 KISA 침해사고 신고 절차를 확인하세요."] if security_signal or malicious_url else [],
            subtype="security_incident",
        ),
        _route(
            "KISA_CALLER_ID_SPOOFING",
            applicable=spoofing_signal,
            confidence=0.92 if spoofing_signal and _has_any(text, SPOOFING_TERMS) else 0.75 if spoofing_signal else 0,
            urgency="normal" if spoofing_signal else "low",
            reasons=["발신번호 변작·거짓표시·번호도용을 의심할 수 있는 표현이 확인되었습니다."] if spoofing_signal else [],
            evidence_refs=[item.source_evidence_id for item in facts.phone_numbers[:3]],
            missing_fields=["수신 일시", "발신번호"] if spoofing_signal and not facts.phone_numbers else [],
            recommended_actions=["통화·문자 원본과 발신번호·수신일시를 보존해 KISA 발신번호 거짓표시 신고를 확인하세요."] if spoofing_signal else [],
            subtype="caller_id_spoofing",
        ),
        _route(
            "KISA_SPAM",
            applicable=spam_signal,
            confidence=0.9 if spam_signal else 0,
            urgency="normal" if spam_signal else "low",
            reasons=["문자·전화·이메일에서 불법스팸·광고성 대량 발송 정황이 확인되었습니다."] if spam_signal else [],
            evidence_refs=[item.evidence_id for item in facts.evidence if item.evidence_type in {"message", "call_log"}][:3],
            missing_fields=["발신번호 또는 발신자", "수신 일시"] if spam_signal and not facts.phone_numbers else [],
            recommended_actions=["원본 문자·통화내역을 보존하고 KISA 불법스팸 신고 절차를 확인하세요."] if spam_signal else [],
            subtype="spam",
        ),
    ]

    applicable_routes = [item for item in routes if item.applicable]
    unknown_fields = list(dict.fromkeys(
        _user_unknown_field(field)
        for field in (
            facts.unknown_fields
            + [field for route in applicable_routes for field in route.missing_fields]
        )
    ))
    summary = (
        f"현재 자료 기준으로 {len(applicable_routes)}개 신고·상담 경로가 함께 검토 대상입니다. "
        "AI 추천은 참고용이며, 각 기관 제출 전 사실관계와 누락 항목을 확인하세요."
        if applicable_routes
        else "현재 자료만으로 특정 기관을 확정하기 어려워요. 추가 사실을 확인한 뒤 원하는 공식 경로를 직접 선택하세요."
    )
    return RoutingAnalysis(
        incident_types=incident_types,
        summary=summary,
        routes=routes,
        unknown_fields=unknown_fields,
        overall_confidence=round(sum(item.confidence for item in applicable_routes) / len(applicable_routes), 2) if applicable_routes else 0,
        analysis_mode="rules",
    )


def _draft_value(value: Any) -> str:
    return _display_value(value)


def _answer_text(request: AnalyzeRequest, key: str) -> str:
    values = sorted(_answers(request, key))
    return " · ".join(ANSWER_LABELS.get(value, value) for value in values)


def _draft(route_id: RouteId, fields: list[tuple[str, str]]) -> RouteDraft:
    present = [(label, value.strip()) for label, value in fields if value and value.strip()]
    missing = [label for label, value in fields if not value or not value.strip()]
    copy_text = "\n".join([ROUTE_SOURCES[route_id].label, "", *(f"- {label}: {value}" for label, value in present)])
    return RouteDraft(
        route_id=route_id,
        title=f"{ROUTE_SOURCES[route_id].label} 제출용 참고 초안",
        fields=dict(present),
        missing_fields=missing,
        copy_text=copy_text,
    )


def build_route_drafts(request: AnalyzeRequest, facts: CaseFacts) -> list[RouteDraft]:
    transfer = _first_transaction(facts)
    date = _first_fact(facts.incident_dates)
    phone = _first_fact(facts.phone_numbers)
    url = _first_fact(facts.urls)
    organization = _first_fact(facts.suspected_organizations)
    counterparty = _first_fact(facts.counterparties)
    account = _draft_value(transfer.account) if transfer else _first_fact(facts.bank_accounts)
    amount = _draft_value(transfer.amount) if transfer else ""
    transfer_date = _draft_value(transfer.occurred_at) if transfer else date
    bank = _draft_value(transfer.receiving_financial_company) if transfer else ""
    message = _first_fact([item.content for item in facts.messages if item.content])
    description = request.additional_info.get("description", "").strip()
    exposed = _answer_text(request, "exposed_info")
    actions = _answer_text(request, "requested_action")
    trade_status = _answer_text(request, "trade_status")
    service = request.additional_info.get("service_or_place", "").strip()
    common_evidence = " · ".join(item.filename for item in facts.evidence)

    return [
        _draft("ECRM", [
            ("피해 일시", transfer_date or date),
            ("피해 금액", amount),
            ("피해 장소·경로", service or ", ".join(item.filename for item in facts.evidence)),
            ("상대방 정보", " · ".join(value for value in (counterparty, phone, account) if value)),
            ("피해 내역", f"피해 유형: {_answer_text(request, 'financial_loss')} · 노출 정보: {exposed}".strip(" ·")),
            ("범죄 피해 과정", description or message or actions),
            ("증거자료", common_evidence),
        ]),
        _draft("KISA_PRIVACY", [
            ("침해·유출 내용", "; ".join(item.normalized_value for item in facts.privacy_indicators)),
            ("발생 일시", date),
            ("유출 주체·상대방", organization or counterparty),
            ("노출 정보", exposed),
            ("현재 조치", request.additional_info.get("current_situation", "").strip()),
            ("증거자료", common_evidence),
        ]),
        _draft("KISA_SECURITY", [
            ("침해 유형", "; ".join(item.normalized_value for item in facts.security_indicators)),
            ("발생 일시", date),
            ("관련 기기·서비스", service),
            ("악성 URL·앱", " · ".join(value for value in (url, request.additional_info.get("app_name", "")) if value)),
            ("현재 상태", request.additional_info.get("current_situation", "").strip()),
            ("증거자료", common_evidence),
        ]),
        _draft("KISA_CALLER_ID_SPOOFING", [
            ("발신번호", phone),
            ("수신 일시", date),
            ("통화·문자 내용", message or description),
            ("변작 의심 이유", "; ".join(item.normalized_value for item in facts.security_indicators if "번호" in item.normalized_value) or description),
            ("증거자료", common_evidence),
        ]),
        _draft("KISA_SPAM", [
            ("발신자·발신번호", " · ".join(value for value in (counterparty, phone) if value)),
            ("수신 일시", date),
            ("스팸 내용", message or description),
            ("URL", url),
            ("증거자료", common_evidence),
        ]),
        _draft("VOICE_PHISHING_1394", [
            ("접촉 방식", " · ".join(CHANNEL_LABELS.get(channel, channel) for channel in request.channels)),
            ("의심 전화번호", phone),
            ("사칭기관", organization),
            ("송금 여부·시각·금액", " · ".join(value for value in ("있음" if _actual_transfer(request, facts) else "확인 필요", transfer_date, amount) if value)),
            ("상대 계좌·수취인", " · ".join(value for value in (account, counterparty) if value)),
            ("사이트·URL", url),
            ("피해 경위", description or message or actions),
        ]),
        _draft("FINANCIAL_PAYMENT_STOP", [
            ("송금 일시", transfer_date),
            ("송금 금액", amount),
            ("송금 금융회사", bank),
            ("사기이용 의심계좌", account),
            ("수취인", counterparty),
            ("피해 경위", description or message or actions),
        ]),
    ]


ROUTING_JSON_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "incident_types": {"type": "array", "items": {"type": "string"}, "maxItems": 8},
        "summary": {"type": "string", "maxLength": 500},
        "routes": {
            "type": "array",
            "maxItems": 7,
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "route_id": {"type": "string", "enum": list(SUPPORTED_ROUTE_IDS)},
                    "applicable": {"type": "boolean"},
                    "confidence": {"type": "number", "minimum": 0, "maximum": 1},
                    "evidence_refs": {"type": "array", "items": {"type": "string"}, "maxItems": 4},
                    "missing_fields": {"type": "array", "items": {"type": "string"}, "maxItems": 8},
                },
                "required": ["route_id", "applicable", "confidence", "evidence_refs", "missing_fields"],
            },
        },
    },
    "required": ["incident_types", "summary", "routes"],
}


def _ai_context(request: AnalyzeRequest, facts: CaseFacts, external_lookup: ExternalLookup) -> str:
    answers = "\n".join(f"{key}: {value}" for key, value in request.answers.items())
    lookup = "\n".join(
        f"{item.display_value}: {item.status}" for item in (*external_lookup.urls, *external_lookup.phones)
    )
    return "\n".join(part for part in (
        masked_case_facts_context(facts),
        "사용자 답변(실제 행동 확인용):\n" + answers if answers else "",
        "외부 조회 상태(값은 이미 마스킹됨):\n" + lookup if lookup else "",
    ) if part)[:11000]


class RoutingAnalyzer:
    def __init__(self, *, client: httpx.Client | None = None) -> None:
        self.client = client

    def analyze(self, request: AnalyzeRequest, facts: CaseFacts, external_lookup: ExternalLookup) -> RoutingAnalysis:
        baseline = build_rule_routing(request, facts, external_lookup)
        api_key = os.getenv("OPENAI_API_KEY", "").strip()
        context = _ai_context(request, facts, external_lookup)
        if not api_key or not context:
            return baseline
        try:
            response = self._post(api_key, context)
            response.raise_for_status()
            parsed = json.loads(response_output_text(response.json()))
        except (httpx.HTTPError, ValueError, TypeError, json.JSONDecodeError):
            return baseline
        return self._merge_model_hints(baseline, parsed, facts)

    def _merge_model_hints(self, baseline: RoutingAnalysis, parsed: Any, facts: CaseFacts) -> RoutingAnalysis:
        if not isinstance(parsed, dict):
            return baseline
        allowed_refs = {item.evidence_id for item in facts.evidence}
        by_id = {item.route_id: item for item in baseline.routes}
        for item in parsed.get("routes", []):
            if not isinstance(item, dict) or item.get("route_id") not in by_id:
                continue
            route = by_id[item["route_id"]]
            # The model cannot activate an unsupported route or hide a rule
            # route. It may only lower confidence and add provenance-safe gaps.
            if route.applicable:
                confidence = item.get("confidence")
                if isinstance(confidence, (int, float)):
                    route.confidence = min(route.confidence, max(0, min(1, float(confidence))))
                refs = [ref for ref in item.get("evidence_refs", []) if ref in allowed_refs]
                route.evidence_refs = list(dict.fromkeys((*route.evidence_refs, *refs)))
                missing = [field for field in item.get("missing_fields", []) if isinstance(field, str) and field.strip()]
                route.missing_fields = list(dict.fromkeys((*route.missing_fields, *missing)))
        incident_types = [
            label
            for item in parsed.get("incident_types", [])
            if isinstance(item, str) and 1 <= len(item.strip()) <= 80
            for label in [_user_incident_label(item)]
            if label
        ]
        summary = parsed.get("summary") if isinstance(parsed.get("summary"), str) else baseline.summary
        if not 20 <= len(summary.strip()) <= 500:
            summary = baseline.summary
        return baseline.model_copy(update={
            "incident_types": list(dict.fromkeys(incident_types)) or baseline.incident_types,
            "summary": summary.strip(),
            "routes": list(by_id.values()),
            "analysis_mode": "ai",
        })

    def _post(self, api_key: str, context: str) -> httpx.Response:
        payload = {
            "model": LUNA_MODEL,
            "input": [
                {
                    "role": "system",
                    "content": (
                        "You analyze Korean financial harm evidence for routing. Return only the supplied route IDs. "
                        "Do not decide legal liability, do not invent institutions, and do not infer a completed user action "
                        "from OCR wording alone. Use user answers for completed actions. Keep confidence conservative."
                    ),
                },
                {"role": "user", "content": context},
            ],
            "text": {
                "format": {
                    "type": "json_schema",
                    "name": "finance_sos_routing_analysis",
                    "strict": True,
                    "schema": ROUTING_JSON_SCHEMA,
                }
            },
        }
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        if self.client is not None:
            return self.client.post(OPENAI_RESPONSES_URL, headers=headers, json=payload, timeout=HTTP_TIMEOUT_SECONDS)
        with httpx.Client() as client:
            return client.post(OPENAI_RESPONSES_URL, headers=headers, json=payload, timeout=HTTP_TIMEOUT_SECONDS)
