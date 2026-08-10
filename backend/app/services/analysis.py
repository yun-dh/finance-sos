from app.schemas import AnalyzeRequest, AnalyzeResponse, Action, GuidanceSource, SimilarCase, Signal
from app.services.retrieval import (
    CaseRetriever,
    KnowledgeRetriever,
    build_guidance_query,
    guidance_topics_for,
)


DISCLAIMER = (
    "이 결과는 참고용 안내이며, 최종 판단과 신고·지급정지 여부는 "
    "금융회사와 공식 기관에 확인하세요."
)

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
knowledge_retriever = KnowledgeRetriever(include_for_guidance=True)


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
    results = case_retriever.search(request, top_k=3)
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
        )
        for result in results
    ]


def action_topics_for(
    request: AnalyzeRequest,
    *,
    allowed: tuple[str, ...],
    fallback: tuple[str, ...],
) -> tuple[str, ...]:
    selected = tuple(
        topic for topic in guidance_topics_for(request) if topic in allowed
    )
    return selected or fallback


def official_sources_for(
    request: AnalyzeRequest,
    *terms: str,
    topics: tuple[str, ...],
) -> list[GuidanceSource]:
    query = f"{build_guidance_query(request)}\n{' '.join(terms)}"
    results = knowledge_retriever.search(
        query,
        top_k=2,
        topics=topics,
        situation=request.situation,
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
        for result in results
    ]


def urgent_online_trade_actions_for(request: AnalyzeRequest) -> list[Action]:
    victim_guidance_request = request.model_copy(update={"situation": "victimized"})
    return [
        Action(
            title="거래 금융회사에 즉시 연락하기",
            description="대금을 보냈거나 피해가 발생했다면 거래 금융회사의 공식 고객센터에 연락해 가능한 긴급 조치를 확인하세요.",
            priority="now",
            contact="거래 금융회사 공식 고객센터 · 긴급신고 112",
            steps=[
                "판매자가 알려준 번호가 아닌 금융회사 공식 앱·홈페이지의 고객센터를 이용하세요.",
                "송금 시각, 금액, 상대 계좌와 거래 게시글 정보를 함께 준비하세요.",
                "상담 접수번호와 안내받은 내용을 기록하세요.",
            ],
            sources=official_sources_for(
                victim_guidance_request,
                "이미 송금",
                "거래 금융회사",
                "지급정지",
                topics=("transfer_stop",),
            ),
        ),
        Action(
            title="온라인 거래 자료 보관하기",
            description="게시글·판매자 프로필·대화·결제 내역을 삭제하지 말고 원본 상태로 보관하세요.",
            priority="next",
            steps=[
                "상품 게시글과 판매자 프로필 전체 화면을 보관하세요.",
                "대화 내용, 계좌·결제 정보, 송금·승인 내역을 함께 정리하세요.",
                "플랫폼 안에서 신고·분쟁 접수 경로가 있는지 확인하세요.",
            ],
            sources=official_sources_for(
                request,
                "온라인 거래",
                "판매자 정보",
                "게시글",
                "대화",
                "입금 내역",
                topics=("online_trade",),
            ),
        ),
        Action(
            title="경찰 신고 절차 확인하기",
            description="정리한 거래 자료로 경찰청 사이버범죄 신고 절차를 확인하세요.",
            priority="check",
            contact="긴급신고 112",
            steps=[
                "피해 시점, 금액, 상대방 정보와 거래 경위를 시간순으로 적으세요.",
                "이체내역서와 대화내역 등 피해를 보여주는 자료를 준비하세요.",
                "온라인 접수 뒤 경찰서 방문이나 추가 진술이 필요할 수 있음을 확인하세요.",
            ],
            sources=official_sources_for(
                victim_guidance_request,
                "사이버범죄 신고",
                "온라인 거래 피해",
                "증빙자료",
                topics=("police_evidence",),
            ),
        ),
    ]


def analyze_case(request: AnalyzeRequest) -> AnalyzeResponse:
    extracted_signals = ocr_signals(request)
    ocr_financial_loss = ocr_contains(request, OCR_FINANCIAL_LOSS_TERMS)
    trade_statuses = set(answer_values(request, "trade_status"))
    has_urgent_trade_status = bool(
        trade_statuses.intersection(
            {"payment_sent", "delivery_missing", "seller_disappeared"}
        )
    )
    has_caution_trade_status = "seller_off_platform" in trade_statuses

    if request.situation == "victimized":
        transferred = has_answer(
            request,
            "financial_loss",
            "transfer",
            "payment",
            "cash_or_asset",
        ) or request.answers.get("transfer") == "네, 보냈어요"
        transferred = transferred or ocr_financial_loss
        info_leaked = any(
            value in {"identity_document", "card_details", "account_number", "credentials", "verification_code"}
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

        if transferred or info_leaked or device_compromised or has_urgent_trade_status:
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
            if has_urgent_trade_status:
                victim_signals.append(
                    Signal(
                        title="온라인 거래 피해 신호가 확인됐어요",
                        description="대금 송금·미배송·판매자 연락 두절이 있었다면 거래 자료를 보관하고 공식 신고 절차를 확인하세요.",
                    )
                )

            return AnalyzeResponse(
                risk_level="urgent",
                summary="즉시 확인이 필요한 상황이에요",
                signals=victim_signals + [
                    Signal(
                        title="피해 직후 대응이 중요해요",
                        description="추가 연락과 추가 송금을 중단하고 거래 내역을 보관하세요.",
                    ),
                ],
                similar_cases=similar_cases_for(request),
                actions=[
                    Action(
                        title="거래 금융회사에 즉시 연락하기",
                        description="거래한 금융회사의 공식 고객센터에 연락해 피해 사실을 알리고 지급정지·계좌 보호 가능 여부를 확인하세요.",
                        priority="now",
                        contact="전기통신금융사기 통합대응단 1394",
                        steps=[
                            "은행 앱이나 문자에 적힌 번호가 아닌 공식 홈페이지·카드 뒷면의 대표번호를 사용하세요.",
                            "이체·결제 시각, 금액, 상대 계좌 또는 승인번호를 메모하세요.",
                            "상담 접수번호와 상담 시각을 기록하세요.",
                        ],
                        sources=official_sources_for(
                            request,
                            "금융회사",
                            "공식 대표번호",
                            "보이스피싱 예방",
                            topics=action_topics_for(
                                request,
                                allowed=("transfer_stop", "card_payment", "malicious_app", "cash_voucher"),
                                fallback=("transfer_stop",),
                            ),
                        ),
                    ),
                    Action(
                        title="경찰 신고 안내 확인하기",
                        description="피해 사실을 설명할 자료를 정리해 경찰청 사이버범죄 신고 절차를 확인하세요.",
                        priority="next",
                        contact="긴급신고 112",
                        steps=[
                            "신분증, 이체내역서, 메신저 대화내역, 통화기록을 삭제하지 말고 보관하세요.",
                            "피해 시점, 피해 금액, 상대방 정보, 상대방이 요구한 내용을 시간순으로 적으세요.",
                            "온라인 신고 후 경찰서 방문이나 추가 진술이 필요할 수 있음을 확인하세요.",
                        ],
                        sources=official_sources_for(
                            request,
                            "신고",
                            "증빙자료",
                            "이체내역서",
                            "메신저 대화",
                            topics=action_topics_for(
                                request,
                                allowed=("police_evidence",),
                                fallback=("police_evidence",),
                            ),
                        ),
                    ),
                    Action(
                        title="비밀번호와 인증수단 점검하기",
                        description="금융앱 로그인 정보나 인증수단이 노출되었다면 공식 앱·금융회사 안내에 따라 즉시 변경하세요.",
                        priority="check",
                        contact="금융감독원 1332",
                        steps=[
                            "같은 비밀번호를 사용하는 다른 서비스도 함께 변경하세요.",
                            "인증번호·OTP·보안카드가 노출되었다면 금융회사에 재발급 또는 이용정지를 문의하세요.",
                            "악성 앱이나 원격제어가 의심되면 해당 기기에서 금융 업무를 계속하지 마세요.",
                        ],
                        sources=official_sources_for(
                            request,
                            "비밀번호",
                            "인증번호",
                            "악성 앱",
                            "원격제어",
                            topics=action_topics_for(
                                request,
                                allowed=("credential_exposure", "identity_exposure", "malicious_app"),
                                fallback=("credential_exposure",),
                            ),
                        ),
                    ),
                ],
                disclaimer=DISCLAIMER,
                ocr_text=request.ocr_text,
            )

        return AnalyzeResponse(
            risk_level="caution",
            summary="주의가 필요한 신호가 있어요",
            signals=extracted_signals or [
                Signal(
                    title="피해 여부를 추가로 확인해야 해요",
                    description="송금·정보 입력 여부와 상대방의 요구 내용을 다시 확인하세요.",
                )
            ],
            similar_cases=similar_cases_for(request),
            actions=[
                Action(
                    title="추가 연락과 입력을 멈추기",
                    description="상대방과의 대화를 이어가거나 추가 정보를 입력하지 말고, 공식 채널에서 사실을 확인하세요.",
                    priority="now",
                    steps=[
                        "상대방이 보낸 링크·QR코드·앱을 더 열지 마세요.",
                        "추가 송금, 인증번호 전달, 화면공유 요청에 응하지 마세요.",
                        "대화·전화번호·URL·화면을 삭제하지 말고 보관하세요.",
                    ],
                    sources=official_sources_for(
                        request,
                        "링크",
                        "QR코드",
                        "앱 설치",
                        "추가 송금",
                        topics=action_topics_for(
                            request,
                            allowed=(
                                "transfer_stop",
                                "credential_exposure",
                                "identity_exposure",
                                "malicious_app",
                                "smishing_quishing",
                                "impersonation_verification",
                                "online_trade",
                                "loan_fee",
                                "investment_crypto",
                                "cash_voucher",
                            ),
                            fallback=("general_stop",),
                        ),
                    ),
                ),
                Action(
                    title="거래 내역 확인하기",
                    description="은행·카드사 공식 앱이나 홈페이지에서 본인이 직접 최근 거래 내역을 확인하세요.",
                    priority="next",
                    steps=[
                        "상대방이 알려준 링크가 아닌 금융회사 공식 앱을 직접 여세요.",
                        "최근 이체·카드 승인·출금 내역과 모르는 거래가 있는지 확인하세요.",
                        "이상이 있으면 거래 금융회사에 지급정지 가능 여부를 즉시 문의하세요.",
                    ],
                    sources=official_sources_for(
                        request,
                        "거래내역",
                        "이체",
                        "카드 결제",
                        "금융회사",
                        topics=action_topics_for(
                            request,
                            allowed=("transfer_stop", "card_payment", "identity_exposure"),
                            fallback=("transfer_stop",),
                        ),
                    ),
                ),
                Action(
                    title="신고 자료 보관하기",
                    description="피해 여부를 확인하는 동안에도 대화·거래·통화 자료를 삭제하지 말고 함께 정리하세요.",
                    priority="check",
                    contact="긴급신고 112",
                    steps=[
                        "상대방과의 대화, 게시글, 발신번호와 URL을 원본 상태로 보관하세요.",
                        "이체·결제 내역과 발생 시각을 함께 기록하세요.",
                        "온라인 신고 뒤 경찰서 방문이나 추가 진술이 필요할 수 있음을 확인하세요.",
                    ],
                    sources=official_sources_for(
                        request,
                        "신고",
                        "증빙자료",
                        "이체내역서",
                        "대화내역",
                        topics=("police_evidence",),
                    ),
                ),
            ],
            disclaimer=DISCLAIMER,
            ocr_text=request.ocr_text,
        )

    suspicious_signals = extracted_signals.copy()
    channel_signals = {
        "message": Signal(
            title="문자나 메신저로 연락을 받았어요",
            description="상대방 정보와 대화 내용을 보관하고, 메시지에 포함된 링크는 더 열지 마세요.",
        ),
        "phone": Signal(
            title="전화로 연락을 받았어요",
            description="통화에서 들은 요구 내용과 발신번호를 공식 채널에서 다시 확인하세요.",
        ),
        "email": Signal(
            title="이메일로 연락을 받았어요",
            description="발신자 주소와 본문 링크가 실제 기관의 것인지 확인하세요.",
        ),
        "web_qr": Signal(
            title="웹사이트나 QR코드로 유도되었어요",
            description="주소창의 도메인과 QR코드가 연결하는 곳을 확인하기 전에는 정보를 입력하지 마세요.",
        ),
        "app": Signal(
            title="앱 설치나 앱 화면이 관련돼요",
            description="출처가 불분명한 앱의 권한 요청과 추가 실행을 중단하세요.",
        ),
        "social_trade": Signal(
            title="SNS나 온라인 거래를 통해 접근했어요",
            description="상대방 계정과 게시글을 확인할 수 있도록 프로필·게시글·대화를 보관하세요.",
        ),
    }
    selected_channels = request.channels or ([request.channel] if request.channel else [])
    for channel in selected_channels:
        if channel in channel_signals:
            suspicious_signals.append(channel_signals[channel])

    has_financial_loss = has_answer(
        request,
        "financial_loss",
        "transfer",
        "payment",
        "cash_or_asset",
    ) or request.answers.get("transfer") == "네, 보냈어요"
    has_financial_loss = has_financial_loss or ocr_financial_loss
    has_sensitive_exposure = any(
        value in {"identity_document", "card_details", "account_number", "credentials", "verification_code"}
        for value in answer_values(request, "exposed_info")
    ) or request.answers.get("personal_info") in {"네, 입력했어요", "네, 요구했어요"}
    has_digital_action = has_answer(
        request,
        "digital_action",
        "link_clicked",
        "qr_scanned",
        "attachment_opened",
        "app_downloaded",
    ) or has_answer(request, "app_action", "installed", "permission_allowed", "remote_control") or ocr_contains(request, OCR_DIGITAL_TERMS)
    has_requested_sensitive_action = has_answer(
        request,
        "requested_action",
        "transfer_or_withdrawal",
        "loan_repayment",
        "upfront_fee",
        "info_or_code",
        "app_or_remote",
        "secrecy_or_isolation",
    ) or ocr_contains(request, OCR_MONEY_REQUEST_TERMS) or ocr_contains(request, OCR_SENSITIVE_REQUEST_TERMS)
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
    if has_urgent_trade_status:
        suspicious_signals.append(
            Signal(
                title="온라인 거래 피해 신호가 확인됐어요",
                description="대금 송금·미배송·판매자 연락 두절 상태라면 거래 자료를 보관하고 신속히 대응 절차를 확인하세요.",
            )
        )
    elif has_caution_trade_status:
        suspicious_signals.append(
            Signal(
                title="플랫폼 밖 결제를 요구받았어요",
                description="플랫폼의 보호 절차를 벗어난 결제는 중단하고 판매자와 결제 경로를 다시 확인하세요.",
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

    return AnalyzeResponse(
        risk_level=(
            "urgent"
            if has_financial_loss or has_sensitive_exposure or has_urgent_trade_status
            else "caution"
            if has_caution_trade_status or len(suspicious_signals) >= 2
            else "unclear"
        ),
        summary=(
            "즉시 확인이 필요한 상황이에요"
            if has_financial_loss or has_sensitive_exposure or has_urgent_trade_status
            else "주의가 필요한 신호가 있어요"
            if has_caution_trade_status or len(suspicious_signals) >= 2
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
        actions=urgent_online_trade_actions_for(request)
        if has_urgent_trade_status
        else [
            Action(
                title="링크와 앱 사용을 멈추기",
                description="상대방이 보낸 링크·QR·앱을 더 실행하지 말고, 공식 홈페이지나 앱을 직접 이용하세요.",
                priority="now",
                steps=[
                    "링크를 더 누르거나 QR코드를 다시 스캔하지 말고, 출처가 불분명한 앱은 설치하지 마세요.",
                    "이미 실행했다면 추가 입력·권한 허용·화면공유를 중단하고 메시지와 URL을 보관하세요.",
                    "스미싱·큐싱이 의심되면 국번 없이 118 또는 보호나라 카카오톡 채널로 상담하세요.",
                ],
                sources=official_sources_for(
                    request,
                    "링크",
                    "QR코드",
                    "앱 설치",
                    "스미싱",
                    "큐싱",
                    topics=action_topics_for(
                        request,
                        allowed=("smishing_quishing", "malicious_app"),
                        fallback=("smishing_quishing",),
                    ),
                ),
            ),
            Action(
                title="공식 기관에 직접 확인하기",
                description="메시지에 적힌 연락처나 링크가 아닌 기관 공식 홈페이지의 대표번호로 사실을 확인하세요.",
                priority="next",
                contact="금융감독원 1332",
                steps=[
                    "메시지 속 번호를 누르지 말고 기관명을 직접 검색해 공식 홈페이지를 여세요.",
                    "공식 홈페이지에 있는 대표번호로 상대방의 주장과 요청 내용을 확인하세요.",
                    "확인 전에는 개인정보, 인증번호, 계좌정보를 입력하거나 전달하지 마세요.",
                ],
                sources=official_sources_for(
                    request,
                    "공식 대표번호",
                    "기관 사칭",
                    "보이스피싱 예방",
                    topics=action_topics_for(
                        request,
                        allowed=(
                            "impersonation_verification",
                            "online_trade",
                            "loan_fee",
                            "investment_crypto",
                            "cash_voucher",
                            "general_stop",
                        ),
                        fallback=("general_stop",),
                    ),
                ),
            ),
        ],
        disclaimer=DISCLAIMER,
        ocr_text=request.ocr_text,
    )
