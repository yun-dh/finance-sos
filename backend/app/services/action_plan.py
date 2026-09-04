from __future__ import annotations

import re
import logging
from dataclasses import dataclass, replace
from typing import Literal

from app.schemas import (
    Action,
    ActionId,
    AnalyzeRequest,
    ExternalLookup,
    GuidanceSource,
)
from app.services.official_contacts import contacts_for
from app.services.retrieval import KnowledgeRetriever, build_guidance_query


FINANCIAL_LOSS_ORDER = ("transfer", "payment", "cash_or_asset")
FINANCIAL_LOSS_ALIASES = {
    "transfer": "transfer",
    "payment": "payment",
    "cash_or_asset": "cash_or_asset",
    "cash_delivered": "cash_or_asset",
    "voucher_sent": "cash_or_asset",
    "crypto_transferred": "cash_or_asset",
}
DEVICE_COMPROMISE_VALUES = {
    "installed",
    "permission_allowed",
    "remote_control",
    "security_app_deleted",
}
DEVICE_STATUS_VALUES = {"app_still_present", "phone_abnormal"}
CREDENTIAL_EXPOSURE_VALUES = {"credentials", "verification_code"}
IDENTITY_EXPOSURE_VALUES = {"identity_document"}
CARD_EXPOSURE_VALUES = {"card_details"}
DIGITAL_ACTION_VALUES = {
    "link_clicked",
    "qr_scanned",
    "attachment_opened",
    "app_downloaded",
}
PAYMENT_REQUEST_VALUES = {
    "transfer_or_withdrawal",
    "transfer_request",
    "cash_request",
    "loan_repayment",
    "upfront_fee",
}
DIGITAL_REQUEST_VALUES = {
    "app_or_remote",
    "app_install_request",
    "remote_control_request",
}
IMPERSONATION_VALUES = {
    "financial_institution",
    "financial_institution_contact",
    "law_enforcement",
    "law_enforcement_contact",
    "delivery_or_public",
    "public_agency_contact",
    "family_or_friend",
    "family_contact",
}
ONLINE_TRADE_ORDER = (
    "payment_sent",
    "seller_off_platform",
    "delivery_missing",
    "seller_disappeared",
)
PAYMENT_REQUEST_PHRASES = (
    "송금해",
    "송금하라고",
    "송금하라",
    "이체해",
    "이체하라고",
    "이체하라",
    "입금해",
    "입금하라고",
    "입금하라",
    "돈을 보내",
    "선입금",
    "수수료를 보내",
    "상품권을 사",
)
IMPERSONATION_CLUE_TERMS = (
    "금융기관",
    "은행",
    "카드사",
    "경찰",
    "검찰",
    "금융감독원",
    "법원",
    "공공기관",
    "택배",
    "가족",
    "지인",
)

logger = logging.getLogger(__name__)
ActionPriority = Literal["now", "next", "check"]


@dataclass(frozen=True)
class ActionCandidate:
    action_id: ActionId
    priority: ActionPriority
    order_weight: int
    topics: tuple[str, ...]
    contact_ids: tuple[str, ...]


@dataclass(frozen=True)
class ActionTemplate:
    title: str
    description: str
    steps: tuple[str, ...]
    allowed_topics: tuple[str, ...]
    allowed_contact_ids: tuple[str, ...]


ACTION_TEMPLATES: dict[ActionId, ActionTemplate] = {
    "isolate_compromised_device": ActionTemplate(
        title="휴대폰 네트워크를 끄고 안전한 기기를 사용하세요",
        description=(
            "원격제어·의심 앱이 작동할 수 있는 기기를 먼저 네트워크에서 "
            "분리하고 다른 안전한 기기에서 점검 절차를 확인하세요."
        ),
        steps=(
            "휴대폰의 모바일 데이터와 Wi-Fi를 끄세요.",
            "의심 앱과 금융앱을 더 실행하지 마세요.",
            "다른 안전한 기기에서 118에 연락해 악성 앱 점검·삭제 절차를 문의하세요.",
        ),
        allowed_topics=("malicious_app",),
        allowed_contact_ids=("kisa_118",),
    ),
    "request_transfer_stop": ActionTemplate(
        title="거래 금융회사에 즉시 지급정지를 요청하세요",
        description=(
            "송금 피해가 확인됐다면 거래 금융회사 공식 고객센터에 즉시 연락해 "
            "지급정지 가능 여부를 확인하세요."
        ),
        steps=(
            "상대방이 준 번호가 아닌 금융회사 공식 고객센터를 이용하세요.",
            "이체 시각·금액·상대 계좌를 준비하세요.",
            "접수번호와 필요한 후속 서류 안내를 기록하세요.",
        ),
        allowed_topics=("transfer_stop",),
        allowed_contact_ids=("transaction_financial_company",),
    ),
    "block_card_payment": ActionTemplate(
        title="카드사 공식 고객센터에 결제 차단을 문의하세요",
        description=(
            "카드·간편결제 피해가 확인됐다면 카드사 공식 채널에서 승인내역과 "
            "이용정지·재발급·이의제기 절차를 확인하세요."
        ),
        steps=(
            "카드 뒷면 또는 카드사 공식 앱의 고객센터 번호를 이용하세요.",
            "최근 승인내역에서 본인이 하지 않은 결제를 확인하세요.",
            "이용정지·재발급·이의제기 가능 절차를 문의하세요.",
        ),
        allowed_topics=("card_payment",),
        allowed_contact_ids=("transaction_financial_company",),
    ),
    "secure_exposed_card": ActionTemplate(
        title="노출된 카드를 정지하고 재발급을 문의하세요",
        description=(
            "카드번호·CVC가 노출됐다면 카드사 공식 고객센터에서 이용정지·재발급과 "
            "승인내역 확인 절차를 진행하세요."
        ),
        steps=(
            "카드 뒷면 또는 카드사 공식 앱의 고객센터 번호를 이용하세요.",
            "카드 이용정지와 재발급을 요청하세요.",
            "최근 승인내역에서 본인이 하지 않은 결제가 있는지 확인하세요.",
        ),
        allowed_topics=("card_payment", "credential_exposure"),
        allowed_contact_ids=("transaction_financial_company",),
    ),
    "stop_cash_or_asset_handoff": ActionTemplate(
        title="추가 현금·상품권·가상자산 전달을 멈추고 신고하세요",
        description=(
            "이미 현금이나 자산을 전달했다면 추가 전달을 중단하고 상대방과 "
            "전달 수단의 기록을 보존하세요."
        ),
        steps=(
            "추가 현금 전달과 상품권 핀번호·가상자산 전송을 중단하세요.",
            "상대방 정보와 전달 수단·지갑·상품권 기록을 보존하세요.",
            "112에 피해 사실과 필요한 후속 절차를 문의하세요.",
        ),
        allowed_topics=("cash_voucher", "investment_crypto", "police_evidence"),
        allowed_contact_ids=("police_112",),
    ),
    "protect_credentials": ActionTemplate(
        title="노출된 비밀번호와 인증수단을 보호하세요",
        description=(
            "비밀번호·OTP·보안카드·인증번호가 노출됐다면 안전한 기기에서 "
            "관련 인증수단을 변경하거나 정지하세요."
        ),
        steps=(
            "안전한 기기에서 금융회사 공식 앱·사이트에 직접 접속하세요.",
            "비밀번호를 바꾸고 OTP·보안카드·인증수단 정지·재발급을 문의하세요.",
            "같은 비밀번호를 쓴 금융·이메일 계정도 함께 변경하세요.",
        ),
        allowed_topics=("credential_exposure",),
        allowed_contact_ids=("transaction_financial_company",),
    ),
    "prevent_identity_misuse": ActionTemplate(
        title="명의도용과 추가 금융거래를 예방하세요",
        description=(
            "신분증 정보가 노출됐다면 FINE에서 개인정보 노출 등록 절차를 먼저 "
            "확인하세요."
        ),
        steps=(
            "FINE에서 개인정보 노출 등록 절차를 확인하세요.",
            "노출된 신분증 종류와 노출 시점을 정리하세요.",
            "명의도용이 의심되는 거래가 있는지 확인하세요.",
        ),
        allowed_topics=("identity_exposure",),
        allowed_contact_ids=("fine_privacy_exposure",),
    ),
    "protect_credentials_and_identity": ActionTemplate(
        title="노출된 인증·신원정보를 함께 보호하세요",
        description=(
            "인증수단과 신원정보가 함께 노출됐으므로 금융 인증수단 보호와 "
            "명의도용 예방 절차를 연속해서 진행하세요."
        ),
        steps=(
            "안전한 기기에서 비밀번호와 인증수단 정지·재발급을 문의하세요.",
            "FINE에서 개인정보 노출 등록 절차를 확인하세요.",
            "노출 이후 본인이 하지 않은 금융거래가 있는지 확인하세요.",
        ),
        allowed_topics=("credential_exposure", "identity_exposure"),
        allowed_contact_ids=(
            "transaction_financial_company",
            "fine_privacy_exposure",
        ),
    ),
    "secure_multiple_financial_channels": ActionTemplate(
        title="사용한 결제·전달 수단을 모두 즉시 차단하세요",
        description=(
            "둘 이상의 결제·전달 수단에서 피해가 확인됐으므로 각 수단의 공식 "
            "채널에 빠짐없이 차단을 요청하세요."
        ),
        steps=(
            "확인된 은행·카드·거래소별 공식 채널에 연락하세요.",
            "112에 피해 사실을 신고하세요.",
            "수단별 접수번호와 조치 결과를 기록하세요.",
        ),
        allowed_topics=(
            "transfer_stop",
            "card_payment",
            "cash_voucher",
            "investment_crypto",
        ),
        allowed_contact_ids=(
            "transaction_financial_company",
            "police_112",
        ),
    ),
    "preserve_evidence_and_report": ActionTemplate(
        title="증거를 보존하고 신고 자료를 준비하세요",
        description=(
            "대화·통화·거래 기록을 삭제하지 말고 피해 경위를 시간순으로 정리해 "
            "신고와 피해구제 절차에 사용하세요."
        ),
        steps=(
            "대화·통화기록·URL·상대 정보·거래내역을 삭제하지 마세요.",
            "피해 시각과 상대방의 요구·본인이 한 행동을 시간순으로 정리하세요.",
            "경찰·금융회사가 안내한 신고·피해구제 서류를 확인하세요.",
        ),
        allowed_topics=("police_evidence",),
        allowed_contact_ids=(),
    ),
    "handle_online_trade_case": ActionTemplate(
        title="거래 증빙을 보존하고 플랫폼·신고 절차를 확인하세요",
        description=(
            "게시글·판매자·대화·결제·배송 기록을 보존하고 플랫폼 신고와 범죄·"
            "소비자 분쟁 절차를 구분해 확인하세요."
        ),
        steps=(
            "게시글·프로필·대화·결제·배송 기록을 보존하세요.",
            "거래 플랫폼의 공식 신고 기능으로 판매자와 거래를 신고하세요.",
            "경찰청 ECRM의 온라인 신고 절차를 확인하세요.",
        ),
        allowed_topics=("online_trade", "police_evidence"),
        allowed_contact_ids=("ecrm",),
    ),
    "stop_suspicious_link_or_app": ActionTemplate(
        title="링크·QR·앱의 추가 실행을 멈추세요",
        description=(
            "의심 링크·QR·첨부파일·앱을 더 실행하지 말고 추가 입력과 권한 허용을 "
            "중단하세요."
        ),
        steps=(
            "링크·QR·첨부파일·앱을 더 열지 마세요.",
            "추가 정보 입력·권한 허용·화면공유를 중단하세요.",
            "118 또는 보호나라의 공식 경로로 상담·제보하세요.",
        ),
        allowed_topics=("smishing_quishing", "malicious_app"),
        allowed_contact_ids=("kisa_118",),
    ),
    "verify_impersonated_entity": ActionTemplate(
        title="상대방이 아닌 공식 대표번호로 직접 확인하세요",
        description=(
            "상대방이 알려준 연락처를 사용하지 말고 해당 기관 공식 홈페이지의 "
            "대표번호로 주장과 요구를 확인하세요."
        ),
        steps=(
            "메시지·통화 속 번호와 링크 사용을 중단하세요.",
            "기관 공식 홈페이지를 직접 열어 대표번호를 확인하세요.",
            "사실 확인 전에는 송금하거나 개인정보를 제공하지 마세요.",
        ),
        allowed_topics=("impersonation_verification",),
        allowed_contact_ids=("integrated_1394",),
    ),
    "stop_suspicious_payment_request": ActionTemplate(
        title="선입금·추가 송금 요구에 응하지 마세요",
        description=(
            "수수료·보증금·대출금·상품권 등 명목의 선입금이나 추가 송금 요구를 "
            "중단하고 공식 채널에서 사실을 확인하세요."
        ),
        steps=(
            "수수료·보증금·투자금·상품권 요구에 응하지 마세요.",
            "상대방이 보낸 계좌·결제 링크·전달 경로를 사용하지 마세요.",
            "보이스피싱 통합신고대응센터 1394에서 확인하세요.",
        ),
        allowed_topics=("loan_fee", "investment_crypto", "cash_voucher", "general_stop"),
        allowed_contact_ids=("integrated_1394",),
    ),
    "general_safe_verification": ActionTemplate(
        title="추가 행동을 멈추고 공식 채널로 확인하세요",
        description=(
            "현재 확인된 정보만으로 특정 피해 조치를 정하기 어려우므로 추가 행동을 "
            "멈추고 관련 기관의 공식 채널에서 확인하세요."
        ),
        steps=(
            "추가 송금·정보 입력·앱 설치를 하지 마세요.",
            "상대가 제공한 연락처 대신 공식 홈페이지를 직접 이용하세요.",
        ),
        allowed_topics=("general_stop",),
        allowed_contact_ids=(),
    ),
}

ACTION_TITLES: dict[ActionId, str] = {
    action_id: template.title for action_id, template in ACTION_TEMPLATES.items()
}

knowledge_retriever = KnowledgeRetriever(include_for_guidance=True)


@dataclass(frozen=True)
class ResponseFacts:
    financial_loss_types: tuple[str, ...]
    device_compromised: bool
    credential_exposed: bool
    identity_exposed: bool
    card_details_exposed: bool
    suspicious_digital_action: bool
    suspicious_payment_request: bool
    impersonation_suspected: bool
    online_trade_state: tuple[str, ...]
    victimized: bool
    malicious_url_detected: bool
    known_clean_url: bool
    public_phone_mentions: bool


def _answer_values(request: AnalyzeRequest, field: str) -> tuple[str, ...]:
    value = request.answers.get(field)
    if isinstance(value, str):
        return (value,)
    if isinstance(value, list):
        return tuple(item for item in value if isinstance(item, str))
    return ()


def _has_any(values: tuple[str, ...], allowed: set[str]) -> bool:
    return bool(set(values).intersection(allowed))


def _normalized_clue_text(request: AnalyzeRequest) -> str:
    text = " ".join(
        [
            request.ocr_text,
            *request.additional_info.values(),
            *request.answer_notes.values(),
        ]
    ).lower()
    return re.sub(r"\s+", " ", text).strip()


def derive_response_facts(
    request: AnalyzeRequest,
    external_lookup: ExternalLookup,
) -> ResponseFacts:
    raw_financial_loss_values = set(_answer_values(request, "financial_loss"))
    financial_loss_values = {
        FINANCIAL_LOSS_ALIASES[value]
        for value in raw_financial_loss_values
        if value in FINANCIAL_LOSS_ALIASES
    }
    trade_values = set(_answer_values(request, "trade_status"))
    if _answer_values(request, "transfer") == ("네, 보냈어요",):
        financial_loss_values.add("transfer")
    if "payment_sent" in trade_values:
        financial_loss_values.add("transfer")
    financial_loss_types = tuple(
        value for value in FINANCIAL_LOSS_ORDER if value in financial_loss_values
    )

    app_values = _answer_values(request, "app_action")
    device_values = _answer_values(request, "device_status")
    device_compromised = _has_any(
        app_values, DEVICE_COMPROMISE_VALUES
    ) or _has_any(device_values, DEVICE_STATUS_VALUES)

    exposure_values = _answer_values(request, "exposed_info")
    legacy_personal_info = _answer_values(request, "personal_info") == (
        "네, 입력했어요",
    )
    credential_exposed = _has_any(
        exposure_values, CREDENTIAL_EXPOSURE_VALUES
    ) or legacy_personal_info
    identity_exposed = _has_any(
        exposure_values, IDENTITY_EXPOSURE_VALUES
    ) or legacy_personal_info
    card_details_exposed = _has_any(exposure_values, CARD_EXPOSURE_VALUES)

    malicious_url_detected = any(
        result.status == "detected" for result in external_lookup.urls
    )
    known_clean_url = bool(external_lookup.urls) and all(
        result.status == "not_detected" for result in external_lookup.urls
    )
    public_phone_mentions = any(
        result.status == "mentions_found" for result in external_lookup.phones
    )
    requested_action_values = _answer_values(request, "requested_action")
    suspicious_digital_action = (
        device_compromised
        or _has_any(_answer_values(request, "digital_action"), DIGITAL_ACTION_VALUES)
        or _has_any(requested_action_values, DIGITAL_REQUEST_VALUES)
        or malicious_url_detected
    )

    clue_text = _normalized_clue_text(request)
    suspicious_payment_request = _has_any(
        requested_action_values, PAYMENT_REQUEST_VALUES
    ) or any(phrase in clue_text for phrase in PAYMENT_REQUEST_PHRASES)
    impersonation_suspected = _has_any(
        _answer_values(request, "caller_claim"), IMPERSONATION_VALUES
    ) or any(term in clue_text for term in IMPERSONATION_CLUE_TERMS)

    online_trade_state = tuple(
        value for value in ONLINE_TRADE_ORDER if value in trade_values
    )

    return ResponseFacts(
        financial_loss_types=financial_loss_types,
        device_compromised=device_compromised,
        credential_exposed=credential_exposed,
        identity_exposed=identity_exposed,
        card_details_exposed=card_details_exposed,
        suspicious_digital_action=suspicious_digital_action,
        suspicious_payment_request=suspicious_payment_request,
        impersonation_suspected=impersonation_suspected,
        online_trade_state=online_trade_state,
        victimized=request.situation == "victimized",
        malicious_url_detected=malicious_url_detected,
        known_clean_url=known_clean_url,
        public_phone_mentions=public_phone_mentions,
    )


def _candidate(
    action_id: ActionId,
    priority: ActionPriority,
    order_weight: int,
    topics: tuple[str, ...],
    contact_ids: tuple[str, ...],
) -> ActionCandidate:
    return ActionCandidate(
        action_id=action_id,
        priority=priority,
        order_weight=order_weight,
        topics=topics,
        contact_ids=contact_ids,
    )


def _financial_topics(loss_types: tuple[str, ...]) -> tuple[str, ...]:
    topics: list[str] = []
    if "transfer" in loss_types:
        topics.append("transfer_stop")
    if "payment" in loss_types:
        topics.append("card_payment")
    if "cash_or_asset" in loss_types:
        topics.extend(("cash_voucher", "investment_crypto"))
    return tuple(topics)


def _build_candidates(
    request: AnalyzeRequest,
    facts: ResponseFacts,
) -> list[ActionCandidate]:
    candidates: list[ActionCandidate] = []

    if facts.device_compromised:
        candidates.append(
            _candidate(
                "isolate_compromised_device",
                "now",
                10,
                ("malicious_app",),
                ("kisa_118",),
            )
        )

    financial_containment = bool(facts.financial_loss_types)
    if len(facts.financial_loss_types) > 1:
        candidates.append(
            _candidate(
                "secure_multiple_financial_channels",
                "now",
                20,
                _financial_topics(facts.financial_loss_types),
                (
                    "transaction_financial_company",
                    "police_112",
                ),
            )
        )
    elif facts.financial_loss_types == ("transfer",):
        candidates.append(
            _candidate(
                "request_transfer_stop",
                "now",
                21,
                ("transfer_stop",),
                ("transaction_financial_company",),
            )
        )
    elif facts.financial_loss_types == ("payment",):
        candidates.append(
            _candidate(
                "block_card_payment",
                "now",
                22,
                ("card_payment",),
                ("transaction_financial_company",),
            )
        )
    elif facts.financial_loss_types == ("cash_or_asset",):
        candidates.append(
            _candidate(
                "stop_cash_or_asset_handoff",
                "now",
                23,
                ("cash_voucher", "investment_crypto", "police_evidence"),
                ("police_112",),
            )
        )

    if facts.card_details_exposed and "payment" not in facts.financial_loss_types:
        card_priority: ActionPriority = (
            "next" if facts.device_compromised or financial_containment else "now"
        )
        candidates.append(
            _candidate(
                "secure_exposed_card",
                card_priority,
                24,
                ("card_payment", "credential_exposure"),
                ("transaction_financial_company",),
            )
        )

    exposure_priority: ActionPriority = (
        "next" if facts.device_compromised or financial_containment else "now"
    )
    if facts.credential_exposed and facts.identity_exposed:
        candidates.append(
            _candidate(
                "protect_credentials_and_identity",
                exposure_priority,
                30,
                ("credential_exposure", "identity_exposure"),
                (
                    "transaction_financial_company",
                    "fine_privacy_exposure",
                ),
            )
        )
    elif facts.credential_exposed:
        candidates.append(
            _candidate(
                "protect_credentials",
                exposure_priority,
                31,
                ("credential_exposure",),
                ("transaction_financial_company",),
            )
        )
    elif facts.identity_exposed:
        candidates.append(
            _candidate(
                "prevent_identity_misuse",
                exposure_priority,
                32,
                ("identity_exposure",),
                ("fine_privacy_exposure",),
            )
        )

    trade_states = set(facts.online_trade_state)
    online_trade = bool(
        trade_states.intersection(
            {
                "payment_sent",
                "seller_off_platform",
                "delivery_missing",
                "seller_disappeared",
            }
        )
    )
    if online_trade:
        trade_priority: ActionPriority = "next" if financial_containment else "now"
        trade_topics = ("online_trade", "police_evidence") if facts.victimized else ("online_trade",)
        trade_contacts = ("ecrm",)
        candidates.append(
            _candidate(
                "handle_online_trade_case",
                trade_priority,
                40,
                trade_topics,
                trade_contacts,
            )
        )
    elif facts.victimized:
        candidates.append(
            _candidate(
                "preserve_evidence_and_report",
                "check",
                90,
                ("police_evidence",),
                (),
            )
        )

    if (
        facts.suspicious_digital_action
        and not facts.device_compromised
        and (
            not facts.known_clean_url
            or _has_any(
                _answer_values(request, "requested_action"),
                DIGITAL_REQUEST_VALUES,
            )
        )
    ):
        digital_topics = ["smishing_quishing"]
        if "app_downloaded" in _answer_values(request, "digital_action"):
            digital_topics.append("malicious_app")
        candidates.append(
            _candidate(
                "stop_suspicious_link_or_app",
                "now",
                50,
                tuple(digital_topics),
                ("kisa_118",),
            )
        )

    if facts.suspicious_payment_request and not financial_containment:
        requested_values = set(_answer_values(request, "requested_action"))
        loan_related = bool(
            requested_values.intersection({"loan_repayment", "upfront_fee"})
        )
        candidates.append(
            _candidate(
                "stop_suspicious_payment_request",
                "now",
                51,
                ("loan_fee",) if loan_related else ("general_stop",),
                ("integrated_1394",),
            )
        )

    if facts.impersonation_suspected or facts.public_phone_mentions:
        has_stopping_action = any(item.priority == "now" for item in candidates)
        candidates.append(
            _candidate(
                "verify_impersonated_entity",
                (
                    "next"
                    if has_stopping_action or facts.public_phone_mentions
                    else "now"
                ),
                52,
                ("impersonation_verification",),
                ("integrated_1394",),
            )
        )

    if not candidates:
        candidates.append(
            _candidate(
                "general_safe_verification",
                "now",
                60,
                ("general_stop",),
                (),
            )
        )

    deduplicated: dict[str, ActionCandidate] = {}
    for candidate in candidates:
        deduplicated.setdefault(candidate.action_id, candidate)
    ordered = sorted(deduplicated.values(), key=lambda item: item.order_weight)
    if len(ordered) > 3:
        logger.warning(
            "action_plan_overflow action_ids=%s",
            ",".join(item.action_id for item in ordered),
        )
    displayed = ordered[:3]
    seen_contact_ids: set[str] = set()
    without_repeated_contacts: list[ActionCandidate] = []
    for candidate in displayed:
        contact_ids = tuple(
            contact_id
            for contact_id in candidate.contact_ids
            if contact_id not in seen_contact_ids
        )
        seen_contact_ids.update(contact_ids)
        without_repeated_contacts.append(
            replace(candidate, contact_ids=contact_ids)
        )
    return without_repeated_contacts


def _title_for(request: AnalyzeRequest, candidate: ActionCandidate) -> str:
    if candidate.action_id == "handle_online_trade_case":
        trade_states = set(_answer_values(request, "trade_status"))
        financial_values = set(_answer_values(request, "financial_loss"))
        if (
            "seller_off_platform" in trade_states
            and "payment_sent" not in trade_states
            and not financial_values.intersection(FINANCIAL_LOSS_ORDER)
        ):
            return "플랫폼 밖 결제를 중단하고 거래를 다시 확인하세요"
    return ACTION_TEMPLATES[candidate.action_id].title


def _description_for(
    request: AnalyzeRequest,
    candidate: ActionCandidate,
) -> str:
    del request
    return ACTION_TEMPLATES[candidate.action_id].description


def _steps_for(
    request: AnalyzeRequest,
    candidate: ActionCandidate,
) -> list[str]:
    template = ACTION_TEMPLATES[candidate.action_id]
    steps = list(template.steps)
    if candidate.action_id == "isolate_compromised_device":
        steps.insert(1, "의심 링크·QR·첨부파일·앱을 더 실행하지 마세요.")
    if candidate.action_id == "secure_multiple_financial_channels":
        channel_steps: list[str] = []
        if "transfer_stop" in candidate.topics:
            channel_steps.append(
                "계좌이체·송금 피해는 거래 금융회사에 즉시 지급정지를 요청하세요."
            )
        if "card_payment" in candidate.topics:
            channel_steps.append(
                "카드·간편결제 피해는 카드사 공식 고객센터에 이용정지와 결제 차단을 문의하세요."
            )
        if {"cash_voucher", "investment_crypto"}.intersection(candidate.topics):
            channel_steps.append(
                "현금·상품권·가상자산은 추가 전달을 멈추고 전달·거래 기록을 보존하세요."
            )
        steps = channel_steps + [
            "112에 확인된 모든 피해 수단을 함께 신고하세요.",
            "수단별 접수번호와 조치 결과를 기록하세요.",
        ]
    return steps


def _official_sources_for(
    request: AnalyzeRequest,
    action_id: ActionId,
    topics: tuple[str, ...],
    title: str,
) -> list[GuidanceSource]:
    query = f"{build_guidance_query(request)}\n{title}"
    try:
        results = knowledge_retriever.search(
            query,
            top_k=2,
            topics=topics,
            situation=request.situation,
        )
    except Exception:
        logger.warning(
            "official_source_lookup_failed action_id=%s topics=%s",
            action_id,
            ",".join(topics),
            exc_info=True,
        )
        return []

    topic_set = set(topics)
    filtered_results = [
        result
        for result in results
        if topic_set.intersection(result.action_topics)
    ]
    if len(filtered_results) != len(results):
        logger.warning(
            "official_source_topic_mismatch action_id=%s topics=%s",
            action_id,
            ",".join(topics),
        )
    return [
        GuidanceSource(
            document_id=result.document_id,
            chunk_id=result.chunk_id,
            action_topics=list(result.action_topics),
            title=result.title,
            description=result.description,
            source_url=result.source_url,
            institution=result.institution,
            published_at=result.published_at,
            similarity=result.similarity,
        )
        for result in filtered_results
    ]


def _materialize_action(
    request: AnalyzeRequest,
    candidate: ActionCandidate,
) -> Action:
    title = _title_for(request, candidate)
    contacts = contacts_for(candidate.contact_ids)
    legacy_contact = (
        f"{contacts[0].label} {contacts[0].value}" if contacts else None
    )
    return Action(
        action_id=candidate.action_id,
        title=title,
        description=_description_for(request, candidate),
        priority=candidate.priority,
        contact=legacy_contact,
        contacts=contacts,
        steps=_steps_for(request, candidate),
        sources=_official_sources_for(
            request,
            candidate.action_id,
            candidate.topics,
            title,
        ),
    )


def _build_action_plan(
    request: AnalyzeRequest,
    external_lookup: ExternalLookup,
) -> list[Action]:
    facts = derive_response_facts(request, external_lookup)
    candidates = _build_candidates(request, facts)
    return [_materialize_action(request, item) for item in candidates]


def _minimum_safe_action() -> Action:
    candidate = _candidate(
        "general_safe_verification",
        "now",
        60,
        ("general_stop",),
        (),
    )
    template = ACTION_TEMPLATES[candidate.action_id]
    contacts = contacts_for(candidate.contact_ids)
    return Action(
        action_id=candidate.action_id,
        title=template.title,
        description=template.description,
        priority=candidate.priority,
        contact=(f"{contacts[0].label} {contacts[0].value}" if contacts else None),
        contacts=contacts,
        steps=list(template.steps),
        sources=[],
    )


def build_action_plan(
    request: AnalyzeRequest,
    external_lookup: ExternalLookup,
) -> list[Action]:
    try:
        return _build_action_plan(request, external_lookup)
    except Exception:
        logger.exception("action_plan_failed code=action_plan_generation_failed")
        return [_minimum_safe_action()]
