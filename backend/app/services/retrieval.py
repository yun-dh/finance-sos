from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.schemas import AnalyzeRequest
from app.services.case_profile import CASE_PROFILE_FIELDS, CaseProfile
from app.services.knowledge_catalog import (
    ALLOWED_GUIDANCE_TOPICS,
    KnowledgeChunk,
    load_knowledge_catalog,
)
from app.services.ocr import mask_sensitive_data


DEFAULT_KNOWLEDGE_DIR = Path(__file__).resolve().parents[2] / "data" / "knowledge"
DEFAULT_CASES_DIR = Path(__file__).resolve().parents[2] / "data" / "cases"
MIN_CASE_SCORE = 0.47
logger = logging.getLogger(__name__)

# These requested actions describe a concrete scam mechanism rather than a
# generic contact.  When the scam family and contact channel also agree, an
# exact match is strong enough to retain the official case even if the
# impersonated persona differs in a blended scam attempt.
HIGH_SPECIFICITY_REQUESTED_ACTIONS = frozenset(
    {
        "repay_loan",
        "pay_fee",
        "crypto_transfer",
        "voucher_pin",
        "remote_control",
        "off_platform_payment",
    }
)

CHANNEL_LABELS = {
    "message": "문자·메신저",
    "phone": "전화",
    "email": "이메일",
    "web_qr": "웹사이트·QR코드",
    "app": "앱 설치·앱 화면",
    "social_trade": "SNS·온라인 거래",
    "other": "기타",
}

ANSWER_LABELS = {
    "financial_loss": "금전 피해",
    "exposed_info": "노출 정보",
    "requested_action": "요구 행동",
    "digital_action": "링크·QR·첨부파일 행동",
    "caller_claim": "상대방 주장 신분",
    "app_action": "앱 관련 행동",
    "trade_status": "거래 상태",
    "transaction_timing": "피해 시점",
    "info_delivery": "정보 전달 방식",
    "device_status": "기기 상태",
    "additional_demand": "추가 요구",
}

VALUE_LABELS = {
    "transfer": "계좌이체·송금",
    "payment": "카드·결제",
    "cash_or_asset": "현금·상품권·가상자산",
    "identity_document": "신분증 사진",
    "card_details": "카드번호·CVC",
    "account_number": "계좌번호",
    "credentials": "비밀번호·금융앱 로그인 정보",
    "verification_code": "인증번호·OTP",
    "transfer_or_withdrawal": "송금·계좌이체·현금 인출",
    "loan_repayment": "대출금 상환",
    "upfront_fee": "공탁금·보증금·수수료·선입금",
    "info_or_code": "개인정보·인증번호 입력",
    "app_or_remote": "앱 설치·원격제어",
    "secrecy_or_isolation": "통화 유지·비밀 유지",
    "link_clicked": "링크 클릭",
    "qr_scanned": "QR코드 스캔",
    "attachment_opened": "첨부파일 열기",
    "app_downloaded": "앱 다운로드",
    "financial_institution": "금융기관",
    "law_enforcement": "수사기관·법원",
    "delivery_or_public": "택배·공공기관",
    "family_or_friend": "가족·지인",
    "loan_or_investment": "대출·투자 상담원",
    "trade_seller": "판매자",
    "installed": "앱 설치",
    "permission_allowed": "접근 권한 허용",
    "remote_control": "원격제어·화면공유",
    "security_app_deleted": "보안 앱 삭제",
    "payment_sent": "대금 송금",
    "seller_off_platform": "플랫폼 밖 결제",
    "delivery_missing": "상품 미배송",
    "seller_disappeared": "판매자 연락 두절",
}

GUIDANCE_TOPIC_ORDER = (
    "transfer_stop",
    "card_payment",
    "credential_exposure",
    "identity_exposure",
    "malicious_app",
    "smishing_quishing",
    "impersonation_verification",
    "online_trade",
    "loan_fee",
    "investment_crypto",
    "cash_voucher",
    "police_evidence",
    "general_stop",
)

GUIDANCE_ANSWER_TOPICS: dict[tuple[str, str], tuple[str, ...]] = {
    ("financial_loss", "transfer"): ("transfer_stop",),
    ("financial_loss", "payment"): ("card_payment",),
    ("financial_loss", "cash_or_asset"): ("cash_voucher",),
    ("exposed_info", "card_details"): ("card_payment",),
    ("exposed_info", "credentials"): ("credential_exposure",),
    ("exposed_info", "verification_code"): ("credential_exposure",),
    ("exposed_info", "identity_document"): ("identity_exposure",),
    ("exposed_info", "account_number"): ("identity_exposure",),
    ("app_action", "installed"): ("malicious_app",),
    ("app_action", "permission_allowed"): ("malicious_app",),
    ("app_action", "remote_control"): ("malicious_app",),
    ("app_action", "security_app_deleted"): ("malicious_app",),
    ("digital_action", "link_clicked"): ("smishing_quishing",),
    ("digital_action", "qr_scanned"): ("smishing_quishing",),
    ("digital_action", "attachment_opened"): ("smishing_quishing",),
    ("digital_action", "app_downloaded"): ("smishing_quishing", "malicious_app"),
    ("requested_action", "transfer_or_withdrawal"): ("transfer_stop",),
    ("requested_action", "info_or_code"): ("credential_exposure", "identity_exposure"),
    ("requested_action", "app_or_remote"): ("malicious_app",),
    ("requested_action", "secrecy_or_isolation"): ("impersonation_verification",),
    ("requested_action", "loan_repayment"): ("loan_fee",),
    ("requested_action", "upfront_fee"): ("loan_fee",),
    ("trade_status", "payment_sent"): ("online_trade",),
    ("trade_status", "seller_off_platform"): ("online_trade",),
    ("trade_status", "delivery_missing"): ("online_trade",),
    ("trade_status", "seller_disappeared"): ("online_trade",),
}

GUIDANCE_CALLER_CLAIM_TOPICS: dict[str, tuple[str, ...]] = {
    "financial_institution": ("impersonation_verification",),
    "law_enforcement": ("impersonation_verification",),
    "delivery_or_public": ("impersonation_verification",),
    "family_or_friend": ("impersonation_verification",),
    "loan_or_investment": ("impersonation_verification",),
    "trade_seller": ("online_trade",),
}

GUIDANCE_DEVICE_COMPROMISE_VALUES = frozenset({"app_still_present", "phone_abnormal"})

GUIDANCE_KEYWORD_TOPICS: tuple[tuple[tuple[str, ...], tuple[str, ...]], ...] = (
    (("투자", "리딩방", "원금보장", "가상자산", "코인", "손실복구"), ("investment_crypto",)),
    (("상품권", "핀번호", "현금 전달"), ("cash_voucher",)),
    (("QR", "큐알", "링크", "앱 설치", "원격제어"), ("smishing_quishing", "malicious_app")),
    (("송금", "이체"), ("transfer_stop",)),
    (("카드", "CVC"), ("card_payment",)),
    (("OTP", "인증번호", "비밀번호"), ("credential_exposure",)),
    (
        (
            "신분증",
            "주민등록번호",
            "명의도용",
            "내 명의 휴대폰",
            "휴대폰 개통",
            "모르는 계좌",
            "계좌 개설",
            "대출 개설",
        ),
        ("identity_exposure",),
    ),
    (("중고거래", "미배송", "판매자 연락두절"), ("online_trade",)),
    (("대출", "보증금", "수수료", "선입금"), ("loan_fee",)),
)


@dataclass(frozen=True)
class KnowledgeResult:
    document_id: str
    chunk_id: str
    title: str
    description: str
    source_url: str
    institution: str
    published_at: str
    action_topics: tuple[str, ...]
    similarity: float


@dataclass(frozen=True)
class CaseRecord:
    case_id: str
    title: str
    case_summary: str
    flow: tuple[str, ...]
    features: tuple[str, ...]
    source_url: str
    institution: str
    published_at: str
    source_type: str
    profile: CaseProfile


@dataclass(frozen=True)
class CaseResult:
    case_id: str
    title: str
    description: str
    flow: tuple[str, ...]
    matched_features: tuple[str, ...]
    source_url: str
    institution: str
    published_at: str
    source_type: str
    similarity: float


def _label(value: Any) -> str:
    return VALUE_LABELS.get(str(value), str(value))


def build_retrieval_query(request: AnalyzeRequest) -> str:
    parts = [
        "사기 의심 상황" if request.situation == "suspicious" else "금융사기 피해 상황"
    ]
    parts.extend(CHANNEL_LABELS.get(channel, channel) for channel in request.channels)

    for key, value in request.answers.items():
        values = value if isinstance(value, list) else [value]
        label = ANSWER_LABELS.get(key, key)
        parts.append(f"{label}: " + ", ".join(_label(item) for item in values))

    for key, value in request.additional_info.items():
        masked = mask_sensitive_data(value)
        if masked.strip():
            parts.append(f"{key}: {masked}")

    if request.ocr_text.strip():
        parts.append(f"OCR 자료: {mask_sensitive_data(request.ocr_text)}")

    return "\n".join(parts)[:12000]


def build_guidance_query(request: AnalyzeRequest) -> str:
    """Build a query for official response procedures, not similar scam cases."""
    parts = [build_retrieval_query(request), "공식 대응 절차 상담 신고 증빙자료"]
    answer_values = {
        key: value if isinstance(value, list) else [value]
        for key, value in request.answers.items()
    }

    if any(value in {"transfer", "payment", "cash_or_asset"} for value in answer_values.get("financial_loss", [])):
        parts.append("금융회사 지급정지 이체내역서 결제내역 피해 금액")
    if any(value in {"identity_document", "card_details", "account_number", "credentials", "verification_code"} for value in answer_values.get("exposed_info", [])):
        parts.append("비밀번호 인증수단 개인정보 노출 변경")
    if any(value in {"installed", "permission_allowed", "remote_control", "security_app_deleted"} for value in answer_values.get("app_action", [])):
        parts.append("악성 앱 원격제어 금융앱 휴대폰 이상")
    if any(value in {"app_still_present", "phone_abnormal"} for value in answer_values.get("device_status", [])):
        parts.append("악성 앱 원격제어 기기 점검")
    if any(value in {"payment_sent", "seller_off_platform", "delivery_missing", "seller_disappeared"} for value in answer_values.get("trade_status", [])):
        parts.append("온라인 거래 피해 신고 증빙자료")

    return "\n".join(parts)[:12000]


def guidance_topics_for(request: AnalyzeRequest) -> tuple[str, ...]:
    topics: set[str] = set()
    answer_values = {
        key: value if isinstance(value, list) else [value]
        for key, value in request.answers.items()
    }

    for key, values in answer_values.items():
        for value in values:
            topics.update(GUIDANCE_ANSWER_TOPICS.get((key, str(value)), ()))

    for value in answer_values.get("caller_claim", []):
        topics.update(GUIDANCE_CALLER_CLAIM_TOPICS.get(str(value), ()))

    for value in answer_values.get("device_status", []):
        if str(value) in GUIDANCE_DEVICE_COMPROMISE_VALUES:
            topics.add("malicious_app")

    if request.answers.get("transfer") == "네, 보냈어요":
        topics.add("transfer_stop")
    if request.answers.get("personal_info") == "네, 입력했어요":
        topics.update(("credential_exposure", "identity_exposure"))

    free_text_parts = [
        mask_sensitive_data(value)
        for value in request.additional_info.values()
        if mask_sensitive_data(value).strip()
    ]
    masked_ocr_text = mask_sensitive_data(request.ocr_text)
    if masked_ocr_text.strip():
        free_text_parts.append(masked_ocr_text)

    normalized_text = "\n".join(free_text_parts).casefold()
    for terms, mapped_topics in GUIDANCE_KEYWORD_TOPICS:
        if any(term.casefold() in normalized_text for term in terms):
            topics.update(mapped_topics)

    if request.situation == "victimized":
        topics.add("police_evidence")

    if not topics:
        return ("general_stop",)

    return tuple(
        topic
        for topic in GUIDANCE_TOPIC_ORDER
        if topic in topics and topic in ALLOWED_GUIDANCE_TOPICS
    )


CASE_FEATURE_LABELS: dict[tuple[str, str], str] = {
    ("financial_loss", "transfer"): "송금",
    ("financial_loss", "payment"): "결제",
    ("financial_loss", "cash_or_asset"): "현금·상품권·가상자산",
    ("exposed_info", "identity_document"): "개인정보·인증정보",
    ("exposed_info", "card_details"): "개인정보·인증정보",
    ("exposed_info", "account_number"): "개인정보·인증정보",
    ("exposed_info", "credentials"): "개인정보·인증정보",
    ("exposed_info", "verification_code"): "개인정보·인증정보",
    ("requested_action", "transfer_or_withdrawal"): "송금",
    ("requested_action", "loan_repayment"): "대출·수수료",
    ("requested_action", "upfront_fee"): "대출·수수료",
    ("requested_action", "info_or_code"): "개인정보·인증정보",
    ("requested_action", "app_or_remote"): "앱 설치·원격제어",
    ("requested_action", "secrecy_or_isolation"): "통화 유지·비밀 유지",
    ("digital_action", "link_clicked"): "링크",
    ("digital_action", "qr_scanned"): "QR코드",
    ("digital_action", "attachment_opened"): "첨부파일",
    ("digital_action", "app_downloaded"): "앱 설치·원격제어",
    ("app_action", "installed"): "앱 설치·원격제어",
    ("app_action", "permission_allowed"): "앱 설치·원격제어",
    ("app_action", "remote_control"): "원격제어",
    ("trade_status", "payment_sent"): "대금 송금",
    ("trade_status", "seller_off_platform"): "플랫폼 밖 결제",
    ("trade_status", "delivery_missing"): "상품 미배송",
    ("trade_status", "seller_disappeared"): "판매자 연락 두절",
    ("caller_claim", "financial_institution"): "금융기관 사칭",
    ("caller_claim", "law_enforcement"): "수사기관 사칭",
    ("caller_claim", "delivery_or_public"): "택배·공공기관 사칭",
    ("caller_claim", "family_or_friend"): "가족·지인 사칭",
    ("caller_claim", "loan_or_investment"): "대출·투자 상담원",
    ("caller_claim", "trade_seller"): "판매자",
}

OCR_CASE_FEATURE_RULES: tuple[tuple[tuple[str, ...], str], ...] = (
    (("택배", "배송조회", "우체국"), "택배·배송"),
    (("청첩장",), "청첩장"),
    (("공문서", "수사기관", "경찰", "검찰", "법원"), "수사기관 사칭"),
    (("은행", "카드사", "금융감독원", "금융기관"), "금융기관 사칭"),
    (("가족", "엄마", "아빠", "아들", "딸", "지인"), "가족·지인 사칭"),
    (("안전계좌", "보증금", "수수료", "대출금", "긴급"), "긴급함·안전계좌"),
    (("링크", "http://", "https://", "url"), "링크"),
    (("qr", "큐알", "qr코드"), "QR코드"),
    (("앱 설치", "앱을 설치", "악성 앱", "원격제어", "원격 지원"), "앱 설치·원격제어"),
    (("전화 가로채기", "전화가 가로채", "모든 전화가 연결"), "전화 가로채기"),
    (("송금", "이체", "입금", "출금"), "송금"),
    (("인증번호", "otp", "비밀번호", "신분증", "카드번호", "계좌번호"), "개인정보·인증정보"),
    (("신용카드", "카드번호", "카드 비밀번호"), "카드정보"),
    (("해외결제", "결제 승인", "주문번호", "결제 완료"), "허위 결제·카드사 사칭"),
    (("투자", "리딩방", "고수익", "원금보장", "상장", "주식", "hts"), "투자·고수익"),
    (("손실보상", "투자복구", "손실 복구"), "손실보상·복구"),
    (("가상자산", "코인", "비트코인"), "가상자산"),
    (("가짜 공문서", "공문서 위조", "금융위원회 명의"), "가짜 공문서"),
    (("유명인", "유명 유튜버", "투자회사 직원"), "유명인·기관 사칭"),
    (("납치", "사고가 났", "구속"), "납치·협박"),
    (("대출", "정부정책자금", "저금리", "대출 승인"), "대출·수수료"),
)

CASE_PROFILE_CHANNEL_SIGNALS: dict[str, dict[str, tuple[str, ...]]] = {
    "message": {"contact_channels": ("sms", "messenger")},
    "phone": {"contact_channels": ("phone",)},
    "email": {"contact_channels": ("email",)},
    "web_qr": {"contact_channels": ("web_qr",)},
    "app": {"contact_channels": ("app",)},
    "social_trade": {"contact_channels": ("social", "marketplace")},
}

CASE_PROFILE_ANSWER_SIGNALS: dict[
    tuple[str, str], dict[str, tuple[str, ...]]
] = {
    ("requested_action", "transfer_or_withdrawal"): {
        "requested_actions": ("transfer_money",),
        "target_assets": ("money", "bank_account"),
        "payment_methods": ("bank_transfer",),
    },
    ("requested_action", "secrecy_or_isolation"): {
        "attack_techniques": ("social_engineering",),
        "urgency_tactics": ("secrecy",),
    },
    ("digital_action", "attachment_opened"): {
        "attack_techniques": ("phishing_link", "malicious_app"),
        "target_assets": ("credentials", "mobile_device"),
    },
    ("caller_claim", "family_or_friend"): {
        "impersonated_entity": ("family_or_friend",),
        "attack_techniques": ("impersonation", "social_engineering"),
    },
    ("caller_claim", "delivery_or_public"): {
        "impersonated_entity": ("delivery_company", "public_agency"),
        "attack_techniques": ("impersonation",),
    },
    ("caller_claim", "trade_seller"): {
        "impersonated_entity": ("seller",),
    },
}

CASE_PROFILE_KEYWORD_SIGNALS: tuple[
    tuple[tuple[str, ...], dict[str, tuple[str, ...]]], ...
] = (
    (
        ("엄마", "아빠", "자녀", "아들", "딸", "휴대폰이 고장", "휴대전화가 고장"),
        {
            "impersonated_entity": ("family_or_friend",),
            "lure": ("family_emergency",),
            "attack_techniques": ("impersonation", "social_engineering"),
        },
    ),
    (
        ("급하", "긴급"),
        {"urgency_tactics": ("time_pressure",)},
    ),
    (
        ("친분", "연애", "연인", "로맨스", "체류비"),
        {
            "impersonated_entity": ("romance_profile",),
            "lure": ("relationship",),
            "attack_techniques": ("social_engineering",),
            "urgency_tactics": ("financial_pressure",),
        },
    ),
    (
        ("채용", "구직", "이력서"),
        {"lure": ("job_offer",)},
    ),
    (
        ("공공기관", "시청", "교도소"),
        {
            "impersonated_entity": ("public_agency",),
            "attack_techniques": ("impersonation", "fake_document"),
        },
    ),
    (
        ("대리구매", "대신 구매", "물품을 대신", "특정 업체", "납품"),
        {
            "lure": ("product_sale",),
            "requested_actions": ("purchase_product",),
            "target_assets": ("product_payment",),
        },
    ),
)

# A single word such as "지원금" or "카드" is not enough to classify a fraud
# family. These rules require a concrete lure and a risky requested action to
# appear together, so the API fallback remains useful without overmatching
# ordinary messages.
CASE_PROFILE_COMPOUND_KEYWORD_SIGNALS: tuple[
    tuple[tuple[str, ...], dict[str, tuple[str, ...]]], ...
] = (
    (
        ("가상자산", "거래소"),
        {
            "fraud_family": ("crypto_asset_fraud",),
            "impersonated_entity": ("crypto_exchange",),
            "lure": ("identity_verification",),
            "requested_actions": ("credentials", "verification_code"),
            "attack_techniques": ("phishing_link", "fake_website"),
            "target_assets": ("credentials", "crypto_asset"),
        },
    ),
    (
        ("지원금", "설치"),
        {
            "fraud_family": ("institution_impersonation", "malware_delivery"),
            "impersonated_entity": ("public_agency",),
            "lure": ("government_policy",),
            "requested_actions": ("click_link", "install_app"),
            "attack_techniques": ("impersonation", "malicious_app"),
            "target_assets": ("mobile_device",),
        },
    ),
    (
        ("카드 배송", "원격제어"),
        {
            "fraud_family": ("payment_fraud",),
            "impersonated_entity": ("card_company", "delivery_company"),
            "lure": ("payment_alert", "delivery_notice"),
            "requested_actions": ("install_app", "remote_control"),
            "attack_techniques": ("impersonation", "malicious_app", "remote_control"),
            "target_assets": ("card", "mobile_device"),
        },
    ),
    (
        ("고액", "아르바이트", "현금"),
        {
            "fraud_family": ("money_mule_recruitment",),
            "lure": ("job_offer",),
            "requested_actions": ("cash_delivery",),
            "attack_techniques": ("social_engineering",),
            "target_assets": ("money",),
        },
    ),
    (
        ("전세", "임대인", "송금"),
        {
            "fraud_family": ("rental_fraud",),
            "impersonated_entity": ("seller",),
            "lure": ("rental_listing",),
            "requested_actions": ("transfer_money", "identity_document"),
            "attack_techniques": ("impersonation",),
            "target_assets": ("money", "identity"),
        },
    ),
    (
        ("배송취소", "환불", "계좌"),
        {
            "fraud_family": ("delivery_scam",),
            "impersonated_entity": ("delivery_company", "seller"),
            "lure": ("delivery_notice", "compensation"),
            "requested_actions": ("click_link", "credentials"),
            "attack_techniques": ("smishing", "phishing_link"),
            "target_assets": ("credentials", "bank_account"),
        },
    ),
)

SAFE_SELF_INITIATED_CRYPTO_TERMS = ("공식 앱", "본인이 요청")
SAFE_VOUCHER_NON_SHARING_TERMS = ("전달하지 않았", "보내지 않았", "요구가 없었")

# Each inner tuple is an OR group and every group must match.  These are
# taxonomy-level expressions shared by multiple official cases, rather than
# one-off strings tied to a single case title.
CASE_PROFILE_ALTERNATIVE_COMPOUND_SIGNALS: tuple[
    tuple[tuple[tuple[str, ...], ...], dict[str, tuple[str, ...]]], ...
] = (
    (
        (("상품권", "기프티콘"), ("핀번호", "pin", "코드 전송")),
        {
            "fraud_family": ("family_impersonation",),
            "impersonated_entity": ("family_or_friend",),
            "lure": ("family_emergency",),
            "requested_actions": ("voucher_pin",),
            "attack_techniques": ("impersonation", "social_engineering"),
            "target_assets": ("money",),
        },
    ),
    (
        (("가상자산", "코인", "지갑"), ("환급", "손실 복구", "피해보상"), ("수수료", "세금", "출금")),
        {
            "fraud_family": ("crypto_asset_fraud",),
            "lure": ("loss_recovery", "compensation"),
            "requested_actions": ("pay_fee", "crypto_transfer"),
            "attack_techniques": ("social_engineering",),
            "target_assets": ("crypto_asset", "money"),
        },
    ),
    (
        (("중고거래", "직거래", "판매자"), ("안전결제 밖", "개인 계좌", "외부 결제", "재입금")),
        {
            "fraud_family": ("online_trade_fraud",),
            "impersonated_entity": ("seller",),
            "lure": ("product_sale",),
            "requested_actions": ("off_platform_payment", "transfer_money"),
            "attack_techniques": ("off_platform_payment",),
            "target_assets": ("money", "product_payment"),
        },
    ),
    (
        (("정책자금", "저금리", "대출 승인"), ("수수료", "보증금", "공탁금", "상환")),
        {
            "fraud_family": ("loan_fraud",),
            "impersonated_entity": ("loan_provider", "financial_institution"),
            "lure": ("loan_approval", "low_interest_loan"),
            "requested_actions": ("pay_fee", "repay_loan", "transfer_money"),
            "target_assets": ("money", "loan_account"),
        },
    ),
    (
        (("리딩방", "원금 보장", "고수익", "상장 임박"), ("입금", "투자", "회원가입비", "수수료")),
        {
            "fraud_family": ("investment_fraud",),
            "impersonated_entity": ("investment_company",),
            "lure": ("high_return",),
            "requested_actions": ("transfer_money", "pay_fee"),
            "attack_techniques": ("social_engineering",),
            "target_assets": ("money",),
        },
    ),
)


def _answer_values(request: AnalyzeRequest, key: str) -> tuple[str, ...]:
    value = request.answers.get(key)
    if value is None:
        return ()
    values = value if isinstance(value, list) else [value]
    return tuple(str(item) for item in values)


def case_profile_for(request: AnalyzeRequest) -> CaseProfile:
    # The question bank is the canonical mapping from UI answer IDs to the
    # fraud taxonomy. Keep its structured answer evidence when building the
    # retrieval profile, then add legacy OCR/free-text rules below.
    from app.services.question_bank import build_profile_for_request

    question_profile = build_profile_for_request(request)
    values: dict[str, list[str]] = {
        field: list(getattr(question_profile, field))
        for field in CASE_PROFILE_FIELDS
    }

    def add_signals(signals: dict[str, tuple[str, ...]]) -> None:
        for field, additions in signals.items():
            for addition in additions:
                if addition not in values[field]:
                    values[field].append(addition)

    for channel in request.channels or ([request.channel] if request.channel else []):
        add_signals(CASE_PROFILE_CHANNEL_SIGNALS.get(channel, {}))

    for key, answer in request.answers.items():
        for item in answer if isinstance(answer, list) else [answer]:
            add_signals(CASE_PROFILE_ANSWER_SIGNALS.get((key, str(item)), {}))

    free_text = "\n".join(request.additional_info.values())
    free_text += f"\n{request.ocr_text}"
    normalized_text = mask_sensitive_data(free_text).casefold()
    for terms, signals in CASE_PROFILE_KEYWORD_SIGNALS:
        if any(term.casefold() in normalized_text for term in terms):
            add_signals(signals)

    for required_terms, signals in CASE_PROFILE_COMPOUND_KEYWORD_SIGNALS:
        if (
            "crypto_asset_fraud" in signals.get("fraud_family", ())
            and all(term in normalized_text for term in SAFE_SELF_INITIATED_CRYPTO_TERMS)
        ):
            continue
        if all(term.casefold() in normalized_text for term in required_terms):
            add_signals(signals)

    for term_groups, signals in CASE_PROFILE_ALTERNATIVE_COMPOUND_SIGNALS:
        if (
            "family_impersonation" in signals.get("fraud_family", ())
            and any(term in normalized_text for term in SAFE_VOUCHER_NON_SHARING_TERMS)
        ):
            continue
        if all(
            any(term.casefold() in normalized_text for term in alternatives)
            for alternatives in term_groups
        ):
            add_signals(signals)

    return CaseProfile(**{field: tuple(field_values) for field, field_values in values.items()})


def _profile_overlap_score(query: CaseProfile, case: CaseProfile) -> float:
    query_tokens = set(query.tokens())
    case_tokens = set(case.tokens())
    if not query_tokens or not case_tokens:
        return 0.0

    overlap = len(query_tokens.intersection(case_tokens))
    if not overlap:
        return 0.0
    return (2 * overlap) / (len(query_tokens) + len(case_tokens))


def _has_conflicting_fraud_family(query: CaseProfile, case: CaseProfile) -> bool:
    """Reject a candidate when both profiles name incompatible primary scam types."""
    return bool(
        query.fraud_family
        and case.fraud_family
        and not set(query.fraud_family).intersection(case.fraud_family)
    )


def _has_specific_action_match(query: CaseProfile, case: CaseProfile) -> bool:
    return bool(
        set(query.fraud_family).intersection(case.fraud_family)
        and set(query.contact_channels).intersection(case.contact_channels)
        and set(query.requested_actions)
        .intersection(case.requested_actions)
        .intersection(HIGH_SPECIFICITY_REQUESTED_ACTIONS)
    )


def _is_unpaid_in_platform_trade(request: AnalyzeRequest) -> bool:
    channels = set(request.channels or ([request.channel] if request.channel else []))
    requested_actions = set(_answer_values(request, "requested_action"))
    exposed_info = set(_answer_values(request, "exposed_info"))
    financial_loss = set(_answer_values(request, "financial_loss"))
    trade_status = set(_answer_values(request, "trade_status"))
    digital_actions = set(_answer_values(request, "digital_action"))
    app_actions = set(_answer_values(request, "app_action"))
    has_free_text = bool(request.ocr_text.strip()) or any(
        value.strip() for value in request.additional_info.values()
    )

    return (
        "social_trade" in channels
        and request.answers.get("caller_claim") == "trade_seller"
        and financial_loss == {"none"}
        and exposed_info == {"none"}
        and requested_actions == {"none"}
        and "no_payment" in trade_status
        and not digital_actions.difference({"none"})
        and not app_actions.difference({"none"})
        and not has_free_text
    )


def case_features_for(request: AnalyzeRequest) -> tuple[str, ...]:
    features: list[str] = []

    def add(feature: str) -> None:
        if feature and feature not in features:
            features.append(feature)

    for channel in request.channels or ([request.channel] if request.channel else []):
        add(CHANNEL_LABELS.get(channel, channel))

    for key, value in request.answers.items():
        values = value if isinstance(value, list) else [value]
        for item in values:
            feature = CASE_FEATURE_LABELS.get((key, str(item)))
            if feature:
                add(feature)

    free_text = "\n".join(request.additional_info.values())
    free_text += f"\n{request.ocr_text}"
    normalized_text = mask_sensitive_data(free_text).casefold()
    for terms, feature in OCR_CASE_FEATURE_RULES:
        if any(term.casefold() in normalized_text for term in terms):
            add(feature)

    return tuple(features)


def _as_text(value: Any) -> str:
    return str(value).strip()


def _as_string_tuple(value: Any) -> tuple[str, ...]:
    if not isinstance(value, list):
        return ()
    return tuple(item for item in (_as_text(item) for item in value) if item)


def load_case_records(
    cases_dir: str | Path = DEFAULT_CASES_DIR,
    *,
    require_profile: bool = False,
) -> list[CaseRecord]:
    directory = Path(cases_dir)
    if not directory.exists():
        return []

    cases: list[CaseRecord] = []
    for path in sorted(directory.glob("*.json")):
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue

        raw_cases = raw.get("cases", []) if isinstance(raw, dict) and "cases" in raw else [raw]
        if not isinstance(raw_cases, list):
            continue

        for item in raw_cases:
            if not isinstance(item, dict):
                continue
            case_id = _as_text(item.get("case_id", ""))
            title = _as_text(item.get("title", ""))
            summary = _as_text(item.get("case_summary", ""))
            features = _as_string_tuple(item.get("features", []))
            flow = _as_string_tuple(item.get("flow", []))
            if not case_id or not title or not summary or not features or not flow:
                continue
            try:
                profile = CaseProfile.from_raw(
                    item.get("profile"),
                    require_all_fields=require_profile,
                )
            except ValueError:
                continue
            cases.append(
                CaseRecord(
                    case_id=case_id,
                    title=title,
                    case_summary=summary,
                    flow=flow,
                    features=features,
                    source_url=_as_text(item.get("source_url", "")),
                    institution=_as_text(item.get("institution", "")),
                    published_at=_as_text(item.get("published_at", "")),
                    source_type=_as_text(item.get("source_type", "공식 자료")),
                    profile=profile,
                )
            )
    return cases


class CaseRetriever:
    """Retrieves concrete, structured cases using lexical and feature overlap scores."""

    def __init__(self, cases_dir: str | Path = DEFAULT_CASES_DIR) -> None:
        self.cases_dir = Path(cases_dir)
        self._cases: list[CaseRecord] = []
        self._vectorizer: TfidfVectorizer | None = None
        self._matrix = None
        self.refresh()

    def refresh(self) -> None:
        self._cases = load_case_records(self.cases_dir)
        if not self._cases:
            self._vectorizer = None
            self._matrix = None
            return

        self._vectorizer = TfidfVectorizer(
            analyzer="char",
            ngram_range=(2, 5),
            sublinear_tf=True,
        )
        corpus = [
            "\n".join((case.title, case.case_summary, *case.flow, *case.features))
            for case in self._cases
        ]
        self._matrix = self._vectorizer.fit_transform(corpus)

    def search(
        self,
        request: AnalyzeRequest,
        top_k: int = 3,
        query_profile: CaseProfile | None = None,
    ) -> list[CaseResult]:
        if not request or not self._cases or self._vectorizer is None or self._matrix is None:
            return []
        if _is_unpaid_in_platform_trade(request):
            return []

        query_text = build_retrieval_query(request)
        query_vector = self._vectorizer.transform([query_text])
        lexical_scores = cosine_similarity(query_vector, self._matrix).ravel()
        query_features = set(case_features_for(request))
        query_profile = query_profile or case_profile_for(request)
        channel_features = set(CHANNEL_LABELS.values())
        specific_query_features = query_features.difference(channel_features)
        ranked: list[CaseResult] = []

        for index, case in enumerate(self._cases):
            if _has_conflicting_fraud_family(query_profile, case.profile):
                continue
            matched_features = tuple(feature for feature in case.features if feature in query_features)
            profile_score = _profile_overlap_score(query_profile, case.profile)
            if specific_query_features and not any(
                feature in specific_query_features for feature in matched_features
            ) and profile_score == 0:
                continue
            case_features = set(case.features)
            if matched_features and query_features:
                precision = len(matched_features) / len(case_features)
                recall = len(matched_features) / len(query_features)
                feature_score = (2 * precision * recall) / (precision + recall)
            else:
                feature_score = 0.0

            lexical_score = float(lexical_scores[index])
            legacy_score = (0.45 * lexical_score) + (0.55 * feature_score)
            profile_combined_score = (
                (0.25 * lexical_score)
                + (0.15 * feature_score)
                + (0.60 * profile_score)
            )
            combined_score = max(legacy_score, profile_combined_score)
            if _has_specific_action_match(query_profile, case.profile):
                combined_score = max(combined_score, MIN_CASE_SCORE)
            if combined_score < MIN_CASE_SCORE:
                continue
            ranked.append(
                CaseResult(
                    case_id=case.case_id,
                    title=case.title,
                    description=case.case_summary,
                    flow=case.flow,
                    matched_features=matched_features,
                    source_url=case.source_url,
                    institution=case.institution,
                    published_at=case.published_at,
                    source_type=case.source_type,
                    similarity=round(combined_score, 4),
                )
            )

        ranked.sort(key=lambda result: result.similarity, reverse=True)
        return ranked[:top_k]


class KnowledgeRetriever:
    """Small local retriever for curated, official knowledge documents."""

    def __init__(
        self,
        knowledge_dir: str | Path = DEFAULT_KNOWLEDGE_DIR,
        *,
        include_for_guidance: bool = False,
    ) -> None:
        self.knowledge_dir = Path(knowledge_dir)
        self.include_for_guidance = include_for_guidance
        self._chunks: list[KnowledgeChunk] = []
        self._vectorizer: TfidfVectorizer | None = None
        self._matrix = None
        self.refresh()

    def refresh(self) -> None:
        self._chunks = self._load_chunks()
        if not self._chunks:
            self._vectorizer = None
            self._matrix = None
            return

        self._vectorizer = TfidfVectorizer(
            analyzer="char",
            ngram_range=(2, 5),
            sublinear_tf=True,
        )
        corpus = [
            f"{chunk.title}\n{chunk.summary}\n{chunk.content}\n{' '.join(chunk.trigger_features)}"
            for chunk in self._chunks
        ]
        self._matrix = self._vectorizer.fit_transform(corpus)

    def search(
        self,
        query: str,
        top_k: int = 3,
        *,
        topics: tuple[str, ...] = (),
        situation: str | None = None,
    ) -> list[KnowledgeResult]:
        if not query.strip() or self._vectorizer is None or self._matrix is None:
            return []

        query_vector = self._vectorizer.transform([query])
        scores = cosine_similarity(query_vector, self._matrix).ravel()
        if not topics and not situation:
            return self._search_legacy(scores, top_k)

        return self._search_guidance(scores, top_k, topics=topics, situation=situation)

    def _search_legacy(self, scores: Any, top_k: int) -> list[KnowledgeResult]:
        ranked_indices = sorted(
            range(len(self._chunks)),
            key=lambda index: scores[index],
            reverse=True,
        )

        results: list[KnowledgeResult] = []
        seen_sources: set[str] = set()
        for index in ranked_indices:
            score = float(scores[index])
            if score <= 0:
                continue
            chunk = self._chunks[index]
            source_key = chunk.source_url or f"{chunk.institution}:{chunk.title}"
            if source_key in seen_sources:
                continue
            seen_sources.add(source_key)
            results.append(self._build_result(chunk, score))
            if len(results) >= top_k:
                break
        return results

    def _search_guidance(
        self,
        lexical_scores: Any,
        top_k: int,
        *,
        topics: tuple[str, ...],
        situation: str | None,
    ) -> list[KnowledgeResult]:
        candidate_indices = self._candidate_indices(topics=topics, situation=situation)

        ranked_candidates: list[tuple[float, int]] = []
        effective_topic_set = set(topics)
        for index in candidate_indices:
            chunk = self._chunks[index]
            topic_overlap = effective_topic_set.intersection(chunk.action_topics)
            topic_score = (
                len(topic_overlap) / len(chunk.action_topics)
                if chunk.action_topics
                else 0.0
            )
            lexical_score = float(lexical_scores[index])
            combined_score = (0.75 * lexical_score) + (0.25 * topic_score)
            ranked_candidates.append((combined_score, index))

        ranked_candidates.sort(key=lambda item: item[0], reverse=True)

        results: list[KnowledgeResult] = []
        seen_sources: set[str] = set()
        for score, index in ranked_candidates:
            chunk = self._chunks[index]
            source_key = chunk.source_url or f"{chunk.institution}:{chunk.title}"
            if source_key in seen_sources:
                continue
            seen_sources.add(source_key)
            results.append(self._build_result(chunk, score))
            if len(results) >= top_k:
                break
        return results

    def _candidate_indices(
        self,
        *,
        topics: tuple[str, ...],
        situation: str | None,
    ) -> list[int]:
        topic_set = set(topics)
        candidate_indices: list[int] = []
        for index, chunk in enumerate(self._chunks):
            if situation and situation not in chunk.situations:
                continue
            if topic_set and not topic_set.intersection(chunk.action_topics):
                continue
            candidate_indices.append(index)
        return candidate_indices

    def _build_result(self, chunk: KnowledgeChunk, score: float) -> KnowledgeResult:
        return KnowledgeResult(
            document_id=chunk.document_id,
            chunk_id=chunk.chunk_id,
            title=chunk.title,
            description=chunk.summary or chunk.content,
            source_url=chunk.source_url,
            institution=chunk.institution,
            published_at=chunk.published_at,
            action_topics=chunk.action_topics,
            similarity=round(score, 4),
        )

    def _load_chunks(self) -> list[KnowledgeChunk]:
        if not self.knowledge_dir.exists():
            return []
        chunks, issues = load_knowledge_catalog(self.knowledge_dir)
        for issue in issues:
            logger.warning(
                "knowledge catalog issue path=%s code=%s message=%s",
                issue.path,
                issue.code,
                issue.message,
            )
        if self.include_for_guidance:
            return chunks
        return [chunk for chunk in chunks if chunk.include_in_similar_cases]
