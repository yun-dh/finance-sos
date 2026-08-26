from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.schemas import AnalyzeRequest
from app.services.knowledge_catalog import (
    ALLOWED_GUIDANCE_TOPICS,
    KnowledgeChunk,
    load_knowledge_catalog,
)
from app.services.ocr import mask_sensitive_data


DEFAULT_KNOWLEDGE_DIR = Path(__file__).resolve().parents[2] / "data" / "knowledge"
DEFAULT_CASES_DIR = Path(__file__).resolve().parents[2] / "data" / "cases"
MIN_CASE_SCORE = 0.2
logger = logging.getLogger(__name__)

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

GUIDANCE_QUERY_HINTS: dict[tuple[str, str], str] = {
    ("financial_loss", "transfer"): "송금 완료 계좌이체 거래 금융회사 지급정지 이체내역서",
    ("financial_loss", "payment"): "모르는 카드 결제 승인내역 부정사용 카드사 신고",
    ("financial_loss", "cash_or_asset"): "현금 전달 상품권 핀번호 요구 중단",
    ("exposed_info", "identity_document"): "신분증 사진 개인정보노출자 사고예방시스템 재발급",
    ("exposed_info", "card_details"): "카드정보 노출 카드 재발급 사용 차단",
    ("exposed_info", "account_number"): "모르는 계좌 대출 개설 조회 본인계좌 일괄지급정지",
    ("exposed_info", "credentials"): "금융앱 로그인 아이디 비밀번호 계정정보 노출 변경",
    ("exposed_info", "verification_code"): "인증번호 OTP 개인정보노출자 사고예방시스템",
    ("app_action", "installed"): "악성 앱 설치 보안점검 의심 앱 삭제",
    ("app_action", "permission_allowed"): "악성 앱 접근 권한 허용 보안점검 앱 삭제",
    ("app_action", "remote_control"): "원격제어 화면공유 금융거래 중단 휴대전화 점검",
    ("app_action", "security_app_deleted"): "보안 앱 삭제 악성 앱 보안점검 재설치",
    ("device_status", "app_still_present"): "악성 앱 남아 있음 보안점검 의심 앱 삭제",
    ("device_status", "phone_abnormal"): "기기 이상 휴대전화 재설정 초기화 전문 점검",
    ("digital_action", "link_clicked"): "문자 링크 URL 클릭 금지 공식 앱 공식 주소",
    ("digital_action", "qr_scanned"): "QR코드 큐싱 가짜 사이트 앱 설치 중단",
    ("digital_action", "attachment_opened"): "스미싱 첨부파일 악성 앱 118 신고 보안점검",
    ("digital_action", "app_downloaded"): "문자 앱 다운로드 악성 앱 설치 보안점검",
    ("caller_claim", "law_enforcement"): "수사기관 경찰 법원 사칭 공식 대표번호 확인",
    ("caller_claim", "financial_institution"): "금융기관 은행 사칭 안전계좌 공식 대표번호 확인",
    ("caller_claim", "family_or_friend"): "가족 지인 사칭 급한 송금 기존 연락처 재확인",
    ("caller_claim", "delivery_or_public"): "택배 공공기관 사칭 공식 대표번호 확인",
    ("requested_action", "loan_repayment"): "대출 사칭 기존 대출 상환 대환대출 송금 중단",
    ("requested_action", "upfront_fee"): "저금리 대출 보증금 수수료 선입금 선수수료 중단",
    ("trade_status", "payment_sent"): "중고거래 대금 송금 피해 대화내역 판매자 정보 증빙",
    ("trade_status", "delivery_missing"): "중고거래 상품 미배송 판매자 연락두절 피해 증빙",
    ("trade_status", "seller_disappeared"): "중고거래 판매자 연락두절 피해 대화내역 증빙",
    ("trade_status", "seller_off_platform"): "중고거래 플랫폼 밖 결제 안전결제 공식 플랫폼",
}

GUIDANCE_QUERY_TEXT_HINTS: tuple[tuple[tuple[str, ...], str], ...] = (
    (("투자리딩방", "리딩방", "원금 보장"), "투자 사기 추가 입금 중단 거래 금융회사 지급정지"),
    (("코인 오지급", "코인 보상", "가상자산 보상"), "가상자산 보상 사칭 URL 링크 중단"),
    (("현금 전달", "직원에게 현금"), "기관 직원 현금 직접 전달 중단"),
    (("상품권 핀", "핀번호 전송"), "상품권 구매 핀번호 전송 중단"),
    (("내 명의 휴대폰", "휴대폰 개통"), "명의도용 엠세이퍼 가입제한서비스 신규 개통 차단"),
    (("모르는 계좌", "대출이 개설", "대출 개설"), "모르는 계좌 대출 개설 계좌정보통합관리 지급정지"),
    (("ECRM", "온라인 신고 후 경찰서"), "ECRM 온라인 접수 경찰서 방문 조사 절차"),
    (("이체내역서", "대화내역"), "경찰 신고 이체내역서 대화내역 증거자료 준비"),
)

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
    contact_channels: tuple[str, ...]
    impersonated_entities: tuple[str, ...]
    lures: tuple[str, ...]
    requested_actions: tuple[str, ...]
    outcomes: tuple[str, ...]


@dataclass(frozen=True)
class CaseResult:
    case_id: str
    title: str
    description: str
    flow: tuple[str, ...]
    matched_features: tuple[str, ...]
    matched_profile: tuple[str, ...]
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

    for key, values in answer_values.items():
        for value in values:
            hint = GUIDANCE_QUERY_HINTS.get((key, str(value)))
            if hint:
                parts.append(hint)

    if request.answers.get("transfer") == "네, 보냈어요":
        parts.append("송금 완료 계좌이체 거래 금융회사 지급정지 이체내역서")

    free_text = "\n".join(
        [
            *(mask_sensitive_data(value) for value in request.additional_info.values()),
            mask_sensitive_data(request.ocr_text),
        ]
    ).casefold()
    for terms, hint in GUIDANCE_QUERY_TEXT_HINTS:
        if any(term.casefold() in free_text for term in terms):
            parts.append(hint)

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
FAMILY_RELATION_TERMS = ("가족", "엄마", "아빠", "아들", "딸", "지인")
FAMILY_IMPERSONATION_CONTEXT_TERMS = (
    "사칭",
    "휴대폰 고장",
    "전화번호가 바뀌",
    "돈 보내",
    "송금",
    "비밀",
    "급히",
    "급한",
    "납치",
    "사고가 났",
    "구속",
)
TRADE_CONTEXT_TERMS = ("중고거래", "온라인 거래", "판매자", "상품", "대금")
TRADE_MISSING_TERMS = ("미배송", "상품이 오지", "상품을 못 받", "물건이 오지", "물건을 못 받")
TRADE_DISAPPEARANCE_TERMS = ("연락 두절", "연락이 끊", "연락을 끊", "판매자 잠적")
TRADE_PAYMENT_TERMS = ("대금을 보냈", "대금 송금", "거래 대금", "결제 완료")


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

    if request.answers.get("transfer") == "네, 보냈어요":
        add("송금")
    if request.answers.get("personal_info") in {"네, 입력했어요", "네, 요구했어요"}:
        add("개인정보·인증정보")

    free_text = "\n".join(request.additional_info.values())
    free_text += f"\n{request.ocr_text}"
    normalized_text = mask_sensitive_data(free_text).casefold()
    for terms, feature in OCR_CASE_FEATURE_RULES:
        if any(term.casefold() in normalized_text for term in terms):
            add(feature)
    if (
        any(term.casefold() in normalized_text for term in FAMILY_RELATION_TERMS)
        and any(
            term.casefold() in normalized_text
            for term in FAMILY_IMPERSONATION_CONTEXT_TERMS
        )
    ):
        add("가족·지인 사칭")
    has_trade_context = any(
        term.casefold() in normalized_text for term in TRADE_CONTEXT_TERMS
    )
    if has_trade_context and any(
        term.casefold() in normalized_text for term in TRADE_MISSING_TERMS
    ):
        add("SNS·온라인 거래")
        add("판매자")
        add("상품 미배송")
    if has_trade_context and any(
        term.casefold() in normalized_text for term in TRADE_DISAPPEARANCE_TERMS
    ):
        add("SNS·온라인 거래")
        add("판매자")
        add("판매자 연락 두절")
    if has_trade_context and any(
        term.casefold() in normalized_text for term in TRADE_PAYMENT_TERMS
    ):
        add("대금 송금")

    return tuple(features)


def _as_text(value: Any) -> str:
    return str(value).strip()


def _as_string_tuple(value: Any) -> tuple[str, ...]:
    if not isinstance(value, list):
        return ()
    return tuple(item for item in (_as_text(item) for item in value) if item)


CASE_PROFILE_FEATURE_GROUPS: dict[str, frozenset[str]] = {
    "contact_channels": frozenset(CHANNEL_LABELS.values()),
    "impersonated_entities": frozenset(
        {
            "금융기관 사칭",
            "수사기관 사칭",
            "택배·공공기관 사칭",
            "가족·지인 사칭",
            "대출·투자 상담원",
            "판매자",
            "허위 결제·카드사 사칭",
            "유명인·기관 사칭",
        }
    ),
    "lures": frozenset(
        {
            "택배·배송",
            "청첩장",
            "긴급함·안전계좌",
            "대출·수수료",
            "납치·협박",
            "투자·고수익",
            "손실보상·복구",
            "원금보장",
            "가짜 공문서",
            "가짜 HTS",
            "가상자산",
        }
    ),
    "requested_actions": frozenset(
        {
            "링크",
            "QR코드",
            "첨부파일",
            "앱 설치·원격제어",
            "원격제어",
            "송금",
            "대금 송금",
            "플랫폼 밖 결제",
            "개인정보·인증정보",
            "카드정보",
            "현금·상품권·가상자산",
            "통화 유지·비밀 유지",
        }
    ),
    "outcomes": frozenset(
        {
            "전화 가로채기",
            "상품 미배송",
            "판매자 연락 두절",
        }
    ),
}
CASE_PROFILE_FIELD_LABELS = {
    "contact_channels": "접촉 경로",
    "impersonated_entities": "사칭 대상",
    "lures": "유인 수법",
    "requested_actions": "요구 행동",
    "outcomes": "피해 결과",
}
CASE_PROFILE_WEIGHTS = {
    "contact_channels": 0.10,
    "impersonated_entities": 0.25,
    "lures": 0.25,
    "requested_actions": 0.30,
    "outcomes": 0.10,
}


def _profile_values(source: dict[str, Any], features: tuple[str, ...], field: str) -> tuple[str, ...]:
    profile = source.get("profile", {})
    if isinstance(profile, dict):
        explicit = _as_string_tuple(profile.get(field, []))
        if explicit:
            return explicit
    allowed = CASE_PROFILE_FEATURE_GROUPS[field]
    return tuple(feature for feature in features if feature in allowed)


def load_case_records(cases_dir: str | Path = DEFAULT_CASES_DIR) -> list[CaseRecord]:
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
                    contact_channels=_profile_values(item, features, "contact_channels"),
                    impersonated_entities=_profile_values(item, features, "impersonated_entities"),
                    lures=_profile_values(item, features, "lures"),
                    requested_actions=_profile_values(item, features, "requested_actions"),
                    outcomes=_profile_values(item, features, "outcomes"),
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

    def search(self, request: AnalyzeRequest, top_k: int = 3) -> list[CaseResult]:
        if not request or not self._cases or self._vectorizer is None or self._matrix is None:
            return []

        query_text = build_retrieval_query(request)
        query_vector = self._vectorizer.transform([query_text])
        lexical_scores = cosine_similarity(query_vector, self._matrix).ravel()
        query_features = set(case_features_for(request))
        channel_features = set(CHANNEL_LABELS.values())
        specific_query_features = query_features.difference(channel_features)
        if not specific_query_features:
            return []
        query_profile = {
            field: query_features.intersection(allowed)
            for field, allowed in CASE_PROFILE_FEATURE_GROUPS.items()
        }
        ranked: list[CaseResult] = []

        for index, case in enumerate(self._cases):
            matched_features = tuple(feature for feature in case.features if feature in query_features)
            if specific_query_features and not any(
                feature in specific_query_features for feature in matched_features
            ):
                continue
            case_features = set(case.features)
            if matched_features and query_features:
                precision = len(matched_features) / len(case_features)
                recall = len(matched_features) / len(query_features)
                feature_score = (2 * precision * recall) / (precision + recall)
            else:
                feature_score = 0.0

            profile_scores: list[tuple[float, float]] = []
            matched_profile: list[str] = []
            for field, weight in CASE_PROFILE_WEIGHTS.items():
                query_values = query_profile[field]
                if not query_values:
                    continue
                case_values = set(getattr(case, field))
                overlap = query_values.intersection(case_values)
                field_score = len(overlap) / len(query_values)
                profile_scores.append((weight, field_score))
                if overlap:
                    matched_profile.append(
                        f"{CASE_PROFILE_FIELD_LABELS[field]} · {', '.join(sorted(overlap))}"
                    )

            profile_score = (
                sum(weight * score for weight, score in profile_scores)
                / sum(weight for weight, _ in profile_scores)
                if profile_scores
                else 0.0
            )
            high_signal_profile_match = any(
                query_profile[field].intersection(set(getattr(case, field)))
                for field in ("impersonated_entities", "lures", "requested_actions", "outcomes")
            )
            if not high_signal_profile_match:
                continue

            lexical_score = float(lexical_scores[index])
            combined_score = (0.20 * lexical_score) + (0.20 * feature_score) + (0.60 * profile_score)
            if combined_score < MIN_CASE_SCORE:
                continue
            ranked.append(
                CaseResult(
                    case_id=case.case_id,
                    title=case.title,
                    description=case.case_summary,
                    flow=case.flow,
                    matched_features=matched_features,
                    matched_profile=tuple(matched_profile),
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
        effective_topics = topics
        if not candidate_indices and situation and topics:
            effective_topics = ("general_stop",)
            candidate_indices = self._candidate_indices(
                topics=effective_topics,
                situation=situation,
            )

        ranked_candidates: list[tuple[float, int]] = []
        effective_topic_set = set(effective_topics)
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
