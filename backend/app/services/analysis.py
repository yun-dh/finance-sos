from app.schemas import AnalyzeRequest, AnalyzeResponse, Action, SimilarCase, Signal


DISCLAIMER = (
    "이 결과는 참고용 안내이며, 최종 판단과 신고·지급정지 여부는 "
    "금융회사와 공식 기관에 확인하세요."
)


def analyze_case(request: AnalyzeRequest) -> AnalyzeResponse:
    if request.situation == "victimized":
        transferred = request.answers.get("transfer") == "네, 보냈어요"
        info_leaked = request.answers.get("personal_info") == "네, 입력했어요"

        if transferred or info_leaked:
            return AnalyzeResponse(
                risk_level="urgent",
                summary="즉시 확인이 필요한 상황이에요",
                signals=[
                    Signal(
                        title="금전 또는 금융정보가 노출되었어요",
                        description="송금이나 금융정보 입력이 있었다면 지체하지 말고 공식 기관에 확인하세요.",
                    ),
                    Signal(
                        title="피해 직후 대응이 중요해요",
                        description="추가 연락과 추가 송금을 중단하고 거래 내역을 보관하세요.",
                    ),
                ],
                similar_cases=[
                    SimilarCase(
                        title="기관 사칭 후 송금을 유도한 사례",
                        description="긴급함을 강조하고 안전계좌나 확인 절차를 이유로 송금을 요구하는 유형입니다.",
                    )
                ],
                actions=[
                    Action(
                        title="거래 금융회사에 즉시 연락하기",
                        description="지급정지 가능 여부와 피해 접수 절차를 먼저 확인하세요.",
                        priority="now",
                    ),
                    Action(
                        title="경찰 신고 안내 확인하기",
                        description="이체 내역, 메시지, 통화 기록을 삭제하지 말고 보관하세요.",
                        priority="next",
                    ),
                    Action(
                        title="비밀번호와 인증수단 점검하기",
                        description="노출된 정보가 있다면 공식 앱이나 금융회사 안내에 따라 변경하세요.",
                        priority="check",
                    ),
                ],
                disclaimer=DISCLAIMER,
            )

        return AnalyzeResponse(
            risk_level="caution",
            summary="주의가 필요한 신호가 있어요",
            signals=[
                Signal(
                    title="피해 여부를 추가로 확인해야 해요",
                    description="송금·정보 입력 여부와 상대방의 요구 내용을 다시 확인하세요.",
                )
            ],
            similar_cases=[
                SimilarCase(
                    title="개인정보를 요구한 연락 사례",
                    description="본인확인이나 환급을 이유로 개인정보를 요구하는 유형이 있습니다.",
                )
            ],
            actions=[
                Action(
                    title="추가 연락과 입력을 멈추기",
                    description="상대방이 안내한 링크나 앱을 더 사용하지 마세요.",
                    priority="now",
                ),
                Action(
                    title="거래 내역 확인하기",
                    description="은행 앱에서 출금·이체 내역을 직접 확인하세요.",
                    priority="next",
                ),
            ],
            disclaimer=DISCLAIMER,
        )

    suspicious_signals = []
    if request.answers.get("link") == "네, 했어요":
        suspicious_signals.append(
            Signal(
                title="링크 클릭 또는 앱 설치가 있었어요",
                description="출처가 불분명한 링크와 앱은 추가 실행을 중단하세요.",
            )
        )
    if request.answers.get("personal_info") == "네, 요구했어요":
        suspicious_signals.append(
            Signal(
                title="개인정보나 금융정보를 요구했어요",
                description="공식 기관은 비밀번호나 인증번호를 요구하지 않는지 확인하세요.",
            )
        )
    if request.answers.get("impersonation") == "네, 그런 것 같아요":
        suspicious_signals.append(
            Signal(
                title="기관 사칭 가능성이 있어요",
                description="상대방이 알려준 번호가 아닌 공식 채널로 직접 확인하세요.",
            )
        )

    return AnalyzeResponse(
        risk_level="caution" if len(suspicious_signals) >= 2 else "unclear",
        summary=(
            "주의가 필요한 신호가 있어요"
            if len(suspicious_signals) >= 2
            else "현재 정보만으로는 판단하기 어려워요"
        ),
        signals=suspicious_signals
        or [
            Signal(
                title="추가 확인이 필요해요",
                description="메시지의 발신자와 요구 내용을 공식 채널에서 다시 확인하세요.",
            )
        ],
        similar_cases=[
            SimilarCase(
                title="문자·메신저로 링크 접속을 유도한 사례",
                description="확인이나 보상을 이유로 링크를 누르게 하는 유형이 있습니다.",
            )
        ],
        actions=[
            Action(
                title="링크와 앱 사용을 멈추기",
                description="상대방이 보낸 링크 대신 공식 홈페이지나 앱을 직접 이용하세요.",
                priority="now",
            ),
            Action(
                title="공식 기관에 직접 확인하기",
                description="메시지에 적힌 연락처가 아닌 공식 채널을 이용하세요.",
                priority="next",
            ),
        ],
        disclaimer=DISCLAIMER,
    )
