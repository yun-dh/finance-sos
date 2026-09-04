import logging

from app.schemas import AnalyzeRequest, AnalyzeResponse, ExternalLookup, RiskLevel, SimilarCase, Signal
from app.services.action_plan import build_action_plan, derive_response_facts
from app.services.case_facts import RawEvidence, build_case_facts
from app.services.external_lookup import lookup_external_targets
from app.services.llm_case_profile import LunaProfileEnricher, merge_profiles
from app.services.official_case_search import OfficialCaseSearch
from app.services.llm_situation_summary import LunaSituationSummarizer
from app.services.retrieval import CaseRetriever
from app.services.routing import RoutingAnalyzer, build_route_drafts


DISCLAIMER = (
    "이 결과는 참고용 안내이며, 최종 판단과 신고·지급정지 여부는 "
    "금융회사와 공식 기관에 확인하세요."
)
logger = logging.getLogger(__name__)

OCR_FINANCIAL_LOSS_TERMS = (
    "이체 완료",
    "송금 완료",
    "결제 완료",
    "출금 완료",
    "입금 완료",
)
OCR_MONEY_REQUEST_TERMS = (
    "송금",
    "이체",
    "안전계좌",
    "보증금",
    "수수료",
    "입금",
    "대출금 상환",
)
OCR_SENSITIVE_REQUEST_TERMS = (
    "인증번호",
    "otp",
    "비밀번호",
    "카드번호",
    "cvc",
    "주민등록번호",
    "신분증",
    "계좌번호",
)
OCR_DIGITAL_TERMS = (
    "앱 설치",
    "원격제어",
    "원격지원",
    "화면공유",
    "링크",
    "http://",
    "https://",
    "qr코드",
    "qr code",
)
OCR_IMPERSONATION_TERMS = (
    "경찰",
    "검찰",
    "금융감독원",
    "은행",
    "카드사",
    "택배",
    "우체국",
    "법원",
)

case_retriever = CaseRetriever()
profile_enricher = LunaProfileEnricher()
official_case_search = OfficialCaseSearch()
situation_summarizer = LunaSituationSummarizer()
routing_analyzer = RoutingAnalyzer()


def answer_values(request: AnalyzeRequest, key: str) -> list[str]:
    value = request.answers.get(key)
    if isinstance(value, list):
        return value
    return [value] if value else []


def has_answer(request: AnalyzeRequest, key: str, *expected: str) -> bool:
    return any(value in expected for value in answer_values(request, key))


def ocr_contains(request: AnalyzeRequest, terms: tuple[str, ...]) -> bool:
    text = request.ocr_text.casefold()
    return any(term.casefold() in text for term in terms)


def ocr_signals(request: AnalyzeRequest) -> list[Signal]:
    signals: list[Signal] = []
    if ocr_contains(request, OCR_FINANCIAL_LOSS_TERMS):
        signals.append(
            Signal(
                title="OCR에서 이체·결제 완료 표현을 확인했어요",
                description="자료에 거래 완료 표현이 보이지만, 실제 피해 여부는 거래 내역과 함께 확인해야 해요.",
            )
        )
    if ocr_contains(request, OCR_MONEY_REQUEST_TERMS):
        signals.append(
            Signal(
                title="OCR에서 금전 요구 표현을 확인했어요",
                description="자료에 송금·입금·수수료 등의 표현이 보이면 상대방이 알려준 계좌로 추가 송금하지 마세요.",
            )
        )
    if ocr_contains(request, OCR_SENSITIVE_REQUEST_TERMS):
        signals.append(
            Signal(
                title="OCR에서 개인정보·인증정보 요구 표현을 확인했어요",
                description="자료에 인증번호·비밀번호·신분증 등의 표현이 보입니다. 실제로 전달했는지는 질문 답변으로 확인해요.",
            )
        )
    if ocr_contains(request, OCR_DIGITAL_TERMS):
        signals.append(
            Signal(
                title="OCR에서 링크·앱·원격제어 표현을 확인했어요",
                description="자료에 링크나 앱 관련 표현이 보이면 추가 실행과 권한 허용을 중단하세요.",
            )
        )
    if ocr_contains(request, OCR_IMPERSONATION_TERMS):
        signals.append(
            Signal(
                title="OCR에서 기관명 또는 사칭 표현을 확인했어요",
                description="자료에 기관명이 보이더라도 상대방이 알려준 번호가 아닌 공식 대표번호로 직접 확인하세요.",
            )
        )
    return signals


def similar_cases_for(request: AnalyzeRequest) -> list[SimilarCase]:
    """Use local curated cases first; external official references only on a miss."""
    from app.services.retrieval import case_profile_for

    base_profile = case_profile_for(request)
    enriched_profile = merge_profiles(base_profile, profile_enricher.enrich(request))
    results = case_retriever.search(request, top_k=3, query_profile=enriched_profile)
    if results:
        return [
        SimilarCase(
            title=result.title,
            description=result.description,
            case_id=result.case_id,
            flow=list(result.flow),
            matched_features=list(result.matched_features),
            source_type=result.source_type,
            source_url=result.source_url,
            institution=result.institution,
            published_at=result.published_at,
            similarity=result.similarity,
            origin="internal_catalog",
        )
        for result in results
        ]

    if not request.external_lookup_consent:
        return []
    return [
        SimilarCase(
            title=result.title,
            description=result.description,
            matched_features=list(result.similar_reasons),
            source_type="공식기관 웹 검색 참고 사례",
            source_url=result.source_url,
            institution=result.institution,
            published_at=result.published_at,
            origin=result.origin,
            verification_status=result.verification_status,
        )
        for result in official_case_search.search(enriched_profile)
    ]


def finalize_analysis_response(
    response: AnalyzeResponse,
    request: AnalyzeRequest,
    *,
    raw_ocr_text: str = "",
    evidence_documents: tuple[RawEvidence, ...] = (),
    transfer_candidates: tuple[object, ...] = (),
) -> AnalyzeResponse:
    external_lookup = lookup_external_targets(
        request,
        raw_ocr_text=raw_ocr_text,
    )
    risk_level, summary, signals = _enrich_with_external_lookup(
        response,
        request,
        external_lookup,
    )
    actions = build_action_plan(request, external_lookup)
    case_facts = build_case_facts(
        request,
        documents=evidence_documents,
        transfer_candidates=transfer_candidates,
    )
    routing_analysis = routing_analyzer.analyze(request, case_facts, external_lookup)
    route_drafts = build_route_drafts(request, case_facts)
    try:
        situation_summary = situation_summarizer.summarize(request)
    except Exception:
        logger.warning(
            "situation_summary_failed code=situation_summary_generation_failed",
            exc_info=True,
        )
        situation_summary = (
            "입력한 내용에서 확인된 사실을 기준으로 대응 순서를 정리했어요."
        )
    return response.model_copy(
        update={
            "risk_level": risk_level,
            "summary": summary,
            "signals": signals,
            "actions": actions,
            "case_facts": case_facts,
            "routing_analysis": routing_analysis,
            "route_drafts": route_drafts,
            "situation_summary": situation_summary,
            "external_lookup": external_lookup,
        }
    )


def _enrich_with_external_lookup(
    response: AnalyzeResponse,
    request: AnalyzeRequest,
    external_lookup: ExternalLookup,
) -> tuple[RiskLevel, str, list[Signal]]:
    detected_urls = [
        result
        for result in external_lookup.urls
        if result.status == "detected"
    ]
    official_phone_only = (
        bool(external_lookup.phones)
        and all(
            result.status == "official_match"
            and result.verification_method == "local_registry"
            for result in external_lookup.phones
        )
        and not detected_urls
    )
    facts = derive_response_facts(request, external_lookup)
    clean_url_without_other_risk = (
        facts.known_clean_url
        and not facts.financial_loss_types
        and not facts.device_compromised
        and not facts.credential_exposed
        and not facts.identity_exposed
        and not facts.suspicious_payment_request
        and not facts.impersonation_suspected
    )
    if not detected_urls:
        summary = response.summary
        risk_level = response.risk_level
        signals = list(response.signals)
        if clean_url_without_other_risk:
            risk_level = "unclear"
            summary = "알려진 위험 목록에서 발견되지 않았어요"
            signals = [
                Signal(
                    title="알려진 위험 URL 목록에서 발견되지 않았어요",
                    description=(
                        "현재 입력한 URL은 Google Web Risk의 알려진 위험 목록에 "
                        "포함되지 않았어요. 새로 만들어진 위험까지 안전하다고 "
                        "보장하는 결과는 아니에요."
                    ),
                )
            ]
        if official_phone_only and response.risk_level == "unclear":
            summary = "공식 대표번호와 일치해요"
        return risk_level, summary, signals

    signals = list(response.signals)
    signals.append(
        Signal(
            title="외부 조회에서 위험 URL이 확인되었어요",
            description=(
                "Google Web Risk의 알려진 위험 목록에 포함된 링크가 있어요. "
                "해당 링크를 열거나 개인정보를 입력하지 마세요."
            ),
        )
    )
    risk_level = response.risk_level
    summary = response.summary
    if risk_level == "unclear":
        risk_level = "caution"
        summary = "외부 조회에서 주의가 필요한 링크가 확인됐어요"
    return risk_level, summary, signals


def analyze_case(
    request: AnalyzeRequest,
    *,
    raw_ocr_text: str = "",
    evidence_documents: tuple[RawEvidence, ...] = (),
    transfer_candidates: tuple[object, ...] = (),
) -> AnalyzeResponse:
    extracted_signals = ocr_signals(request)

    if request.situation == "victimized":
        transferred = has_answer(
            request,
            "financial_loss",
            "transfer",
            "payment",
            "cash_or_asset",
        ) or request.answers.get("transfer") == "네, 보냈어요"
        info_leaked = any(
            value in {"identity_document", "card_details", "credentials", "verification_code"}
            for value in answer_values(request, "exposed_info")
        ) or request.answers.get("personal_info") == "네, 입력했어요"

        device_compromised = has_answer(
            request,
            "app_action",
            "permission_allowed",
            "remote_control",
            "security_app_deleted",
        ) or has_answer(
            request,
            "device_status",
            "app_still_present",
            "phone_abnormal",
        )

        if transferred or info_leaked or device_compromised:
            victim_signals = list(extracted_signals)
            if transferred or info_leaked:
                victim_signals.append(
                    Signal(
                        title="금전 또는 금융정보가 노출되었어요",
                        description="송금이나 금융정보 입력이 있었다면 지체하지 말고 공식 기관에 확인하세요.",
                    )
                )
            if device_compromised:
                victim_signals.append(
                    Signal(
                        title="휴대폰 또는 금융앱 접근 위험이 있어요",
                        description="앱 권한이나 원격제어가 허용되었다면 금융앱과 계좌 상태를 공식 금융회사에 즉시 확인하세요.",
                    )
                )

            response = AnalyzeResponse(
                risk_level="urgent",
                summary="즉시 확인이 필요한 상황이에요",
                signals=victim_signals + [
                    Signal(
                        title="피해 직후 대응이 중요해요",
                        description="추가 연락과 추가 송금을 중단하고 거래 내역을 보관하세요.",
                    ),
                ],
                similar_cases=similar_cases_for(request),
                actions=[],
                disclaimer=DISCLAIMER,
                ocr_text=request.ocr_text,
            )
            return finalize_analysis_response(
                response,
                request,
                raw_ocr_text=raw_ocr_text,
                evidence_documents=evidence_documents,
                transfer_candidates=transfer_candidates,
            )

        response = AnalyzeResponse(
            risk_level="caution",
            summary="주의가 필요한 신호가 있어요",
            signals=extracted_signals or [
                Signal(
                    title="피해 여부를 추가로 확인해야 해요",
                    description="송금·정보 입력 여부와 상대방의 요구 내용을 다시 확인하세요.",
                )
            ],
            similar_cases=similar_cases_for(request),
            actions=[],
            disclaimer=DISCLAIMER,
            ocr_text=request.ocr_text,
        )
        return finalize_analysis_response(
            response,
            request,
            raw_ocr_text=raw_ocr_text,
            evidence_documents=evidence_documents,
            transfer_candidates=transfer_candidates,
        )

    suspicious_signals = extracted_signals.copy()

    has_financial_loss = has_answer(
        request,
        "financial_loss",
        "transfer",
        "payment",
        "cash_or_asset",
    ) or request.answers.get("transfer") == "네, 보냈어요"
    has_sensitive_exposure = any(
        value in {"identity_document", "card_details", "credentials", "verification_code"}
        for value in answer_values(request, "exposed_info")
    ) or request.answers.get("personal_info") in {"네, 입력했어요", "네, 요구했어요"}
    has_digital_action = has_answer(
        request,
        "digital_action",
        "link_clicked",
        "qr_scanned",
        "attachment_opened",
        "app_downloaded",
    ) or has_answer(request, "app_action", "installed", "permission_allowed", "remote_control")
    has_requested_sensitive_action = has_answer(
        request,
        "requested_action",
        "transfer_or_withdrawal",
        "loan_repayment",
        "upfront_fee",
        "info_or_code",
        "app_or_remote",
        "secrecy_or_isolation",
    )
    has_impersonation = has_answer(
        request,
        "caller_claim",
        "financial_institution",
        "law_enforcement",
        "delivery_or_public",
        "family_or_friend",
    ) or request.answers.get("impersonation") == "네, 그런 것 같아요" or ocr_contains(request, OCR_IMPERSONATION_TERMS)

    if has_financial_loss:
        suspicious_signals.append(
            Signal(
                title="금전 피해가 발생했어요",
                description="송금·결제 내역을 보관하고 거래 금융회사에 지급정지 가능 여부를 즉시 확인하세요.",
            )
        )
    if has_sensitive_exposure:
        suspicious_signals.append(
            Signal(
                title="민감한 정보가 노출되었을 수 있어요",
                description="비밀번호·인증수단을 변경하고 개인정보 노출에 따른 추가 피해를 확인하세요.",
            )
        )
    if has_digital_action:
        suspicious_signals.append(
            Signal(
                title="링크·QR·앱 관련 행동이 있었어요",
                description="출처가 불분명한 링크와 앱의 추가 실행을 중단하세요.",
            )
        )
    if has_requested_sensitive_action:
        suspicious_signals.append(
            Signal(
                title="금융정보나 금전 행동을 요구했어요",
                description="공탁금·보증금·대출 상환 등 명목과 관계없이 상대가 지정한 계좌로 보내지 마세요.",
            )
        )
    if has_impersonation:
        suspicious_signals.append(
            Signal(
                title="기관·지인 사칭 가능성이 있어요",
                description="상대방이 알려준 번호가 아닌 공식 대표번호로 직접 사실을 확인하세요.",
            )
        )

    # Backward compatibility for the previous prototype answer keys.
    if request.answers.get("link") == "네, 했어요":
        suspicious_signals.append(
            Signal(
                title="링크 클릭 또는 앱 설치가 있었어요",
                description="출처가 불분명한 링크와 앱은 추가 실행을 중단하세요.",
            )
        )

    response = AnalyzeResponse(
        risk_level=(
            "urgent"
            if has_financial_loss or has_sensitive_exposure
            else "caution"
            if has_digital_action or has_requested_sensitive_action
            else "unclear"
        ),
        summary=(
            "즉시 확인이 필요한 상황이에요"
            if has_financial_loss or has_sensitive_exposure
            else "주의가 필요한 신호가 있어요"
            if has_digital_action or has_requested_sensitive_action
            else "현재 정보만으로는 판단하기 어려워요"
        ),
        signals=suspicious_signals
        or [
            Signal(
                title="추가 확인이 필요해요",
                description="메시지의 발신자와 요구 내용을 공식 채널에서 다시 확인하세요.",
            )
        ],
        similar_cases=similar_cases_for(request),
        actions=[],
        disclaimer=DISCLAIMER,
        ocr_text=request.ocr_text,
    )
    return finalize_analysis_response(
        response,
        request,
        raw_ocr_text=raw_ocr_text,
        evidence_documents=evidence_documents,
        transfer_candidates=transfer_candidates,
    )
