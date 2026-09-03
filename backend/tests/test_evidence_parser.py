from app.services.evidence_parser import parse_transfer_candidates


def test_parses_generic_transfer_receipt_into_one_review_candidate() -> None:
    candidates = parse_transfer_candidates(
        """
        송금 완료
        받는 분 김철수
        신한은행 110-123-456789
        이체 금액 500,000원
        이체 일시 2026.08.13 17:13
        """,
        "transfer.png",
    )

    assert len(candidates) == 1
    candidate = candidates[0]
    assert candidate.source_filename == "transfer.png"
    assert candidate.counterparty == "김철수"
    assert candidate.bank == "신한은행"
    assert candidate.account == "110-123-456789"
    assert candidate.amount == "500,000원"
    assert candidate.occurred_at == "2026-08-13T17:13"
    assert candidate.confidence >= 0.9


def test_marks_known_brand_for_server_side_naver_verification() -> None:
    candidates = parse_transfer_candidates(
        """
        결제 완료
        받는 분 스타벅스
        KB국민은행 123-45-678901
        결제 금액 6,000원
        거래 일시 2026년 8월 13일 오후 5시 13분
        """,
        "brand-payment.png",
    )

    assert len(candidates) == 1
    assert candidates[0].counterparty == "스타벅스"
    assert candidates[0].counterparty_kind == "known_business"


def test_marks_short_known_brand_for_server_side_naver_verification() -> None:
    candidates = parse_transfer_candidates(
        """
        송금 완료
        예금주 배민
        계좌번호 110-123-456789
        송금금액 30,000원
        """,
        "brand-transfer.png",
    )

    assert len(candidates) == 1
    assert candidates[0].counterparty == "배민"
    assert candidates[0].counterparty_kind == "known_business"


def test_keeps_unknown_business_shaped_recipient_for_user_review() -> None:
    candidates = parse_transfer_candidates(
        """
        이체 완료
        예금주 주식회사 새봄상회
        계좌번호 110-123-456789
        이체금액 300,000원
        """,
        "unknown-business.png",
    )

    assert len(candidates) == 1
    assert candidates[0].counterparty == "주식회사 새봄상회"
    assert candidates[0].counterparty_kind == "unverified_business"


def test_does_not_treat_balance_as_transfer_amount() -> None:
    candidates = parse_transfer_candidates(
        """
        이체 완료
        받는 사람 이윤행
        우리은행 1002-345-678901
        잔액 9,500,000원
        """,
        "receipt.png",
    )

    assert len(candidates) == 1
    assert candidates[0].amount is None


def test_requires_transfer_context_and_multiple_correlated_fields() -> None:
    assert parse_transfer_candidates(
        "2026.08.13\n광고 문의 010-1234-5678\n500,000원",
        "message.png",
    ) == []


def test_parses_kakaopay_detail_with_compact_recipient_account() -> None:
    candidates = parse_transfer_candidates(
        """
        상세내역
        문효공
        -140,000원
        카테고리 설정
        이체
        입금처
        NH농협3120196343921
        출금처
        내하나 17491021476107
        이체일시
        2026년 8월 28일 21:27
        받는 분 통장표시
        윤태원
        """,
        "kakaopay-detail.png",
    )

    assert len(candidates) == 1
    candidate = candidates[0]
    assert candidate.bank == "NH농협은행"
    assert candidate.account == "3120196343921"
    assert candidate.amount == "140,000원"
    assert candidate.occurred_at == "2026-08-28T21:27"
    assert candidate.counterparty == "윤태원"
    assert candidate.counterparty_kind == "person"


def test_keeps_multiple_recipient_names_as_review_candidates() -> None:
    candidates = parse_transfer_candidates(
        """
        송금 완료
        수취인 김철수
        수취인 이영희
        NH농협은행 3120196343921
        송금금액 140,000원
        송금일시 2026.08.28 21:27
        """,
        "multiple-recipients.png",
    )

    assert {candidate.counterparty for candidate in candidates} == {"김철수", "이영희"}
