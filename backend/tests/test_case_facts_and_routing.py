from fastapi.testclient import TestClient

from app.main import app
from app.schemas import AnalyzeRequest, TransferCandidate
from app.services.case_facts import RawEvidence, build_case_facts, case_fact_outline, dedupe_transfer_candidates
from app.services.routing import _user_incident_label, build_route_drafts


client = TestClient(app)


def test_local_outline_keeps_transfer_facts_instead_of_screen_chrome() -> None:
    candidate = TransferCandidate(
        id="outline-transfer",
        source_filename="transfer.png",
        bank="NH농협은행",
        account="3120196343921",
        amount="140,000원",
        occurred_at="2026-08-28T21:27",
        counterparty="윤태원",
        confidence=0.92,
        evidence_lines=[],
    )
    facts = build_case_facts(
        AnalyzeRequest(situation="victimized"),
        documents=[RawEvidence("evidence-transfer", "transfer.png", "20:00\n5G\n상세 내역\n이체")],
        transfer_candidates=[candidate],
    )

    outline = case_fact_outline(facts, "20:00\n5G\n카테고리 설정\n메모를 남겨보세요")

    assert "송금 금액" in outline
    assert "140,000원" in outline
    assert "카테고리 설정" not in outline
    assert "5G" not in outline


def test_internal_incident_keys_are_translated_or_hidden() -> None:
    assert _user_incident_label("confirmed_transfer_loss") == "확인된 송금 피해"
    assert _user_incident_label("personal_information_exposure") == "개인정보 노출"
    assert _user_incident_label("some_internal_key") == ""


def test_route_draft_answers_use_user_labels() -> None:
    facts = build_case_facts(AnalyzeRequest(situation="victimized"))
    drafts = build_route_drafts(
        AnalyzeRequest(
            situation="victimized",
            channels=["phone"],
            answers={"exposed_info": ["contact_basic"], "financial_loss": "transfer"},
        ),
        facts,
    )

    privacy = next(item for item in drafts if item.route_id == "KISA_PRIVACY")
    voice = next(item for item in drafts if item.route_id == "VOICE_PHISHING_1394")
    assert privacy.fields["노출 정보"] == "이름·연락처·주소"
    assert voice.fields["접촉 방식"] == "전화"


def applicable_routes(body: dict) -> list[str]:
    return [route["route_id"] for route in body["routing_analysis"]["routes"] if route["applicable"]]


def test_voice_phishing_transfer_routes_to_multiple_paths_with_stop_first() -> None:
    response = client.post(
        "/api/analyze",
        json={
            "situation": "victimized",
            "channels": ["message"],
            "answers": {
                "financial_loss": "transfer",
                "requested_action": "transfer_or_withdrawal",
                "caller_claim": "financial_institution",
            },
            "ocr_text": "카카오톡에서 경찰을 사칭해 안전계좌로 송금하라고 했어요. 이체 완료 2026.09.03 14:32 3,000,000원 국민은행 123-456-789012 홍길동",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert applicable_routes(body)[:3] == [
        "FINANCIAL_PAYMENT_STOP",
        "VOICE_PHISHING_1394",
        "ECRM",
    ]
    assert body["routing_analysis"]["routes"][0]["urgency"] == "critical"
    assert len(body["route_drafts"]) == 7
    assert body["case_facts"]["transactions"]


def test_simple_online_refund_dispute_has_no_financial_reporting_route() -> None:
    response = client.post(
        "/api/analyze",
        json={
            "situation": "victimized",
            "channels": ["social_trade"],
            "additional_info": {
                "description": "온라인 쇼핑몰에서 상품을 주문했지만 배송이 지연되고 환불을 거절했습니다."
            },
        },
    )

    assert response.status_code == 200
    routes = applicable_routes(response.json())
    assert routes == []


def test_normal_bank_transfer_without_scam_signals_does_not_trigger_1394() -> None:
    response = client.post(
        "/api/analyze",
        json={
            "situation": "victimized",
            "channels": ["app"],
            "answers": {"financial_loss": "transfer"},
            "ocr_text": "이체 완료 2026.09.03 14:32 30,000원 국민은행 123-456-789012 홍길동",
        },
    )

    assert response.status_code == 200
    routes = applicable_routes(response.json())
    assert "VOICE_PHISHING_1394" not in routes
    assert "FINANCIAL_PAYMENT_STOP" not in routes
    assert "ECRM" not in routes


def test_privacy_leak_and_consumer_damage_can_route_to_both_without_1394() -> None:
    response = client.post(
        "/api/analyze",
        json={
            "situation": "victimized",
            "channels": ["web_qr"],
            "answers": {"exposed_info": ["identity_document"]},
            "additional_info": {
                "description": "쇼핑몰 사업자가 고객 개인정보를 유출했고 환불도 거절했습니다.",
            },
        },
    )

    assert response.status_code == 200
    routes = applicable_routes(response.json())
    assert "KISA_PRIVACY" in routes
    assert "VOICE_PHISHING_1394" not in routes


def test_security_incident_routes_to_kisa_and_can_also_route_to_ecrm() -> None:
    response = client.post(
        "/api/analyze",
        json={
            "situation": "suspicious",
            "channels": ["app"],
            "answers": {"app_action": "installed"},
            "ocr_text": "계정이 해킹되었고 랜섬웨어와 악성코드 감염 화면이 보입니다.",
        },
    )

    assert response.status_code == 200
    routes = applicable_routes(response.json())
    assert "KISA_SECURITY" in routes
    assert "ECRM" in routes


def test_spoofing_and_smishing_routes_keep_kisa_subtypes_separate() -> None:
    response = client.post(
        "/api/analyze",
        json={
            "situation": "suspicious",
            "channels": ["phone", "message"],
            "answers": {"digital_action": "link_clicked"},
            "ocr_text": "발신번호가 변작된 택배 스미싱 문자입니다. 악성 URL을 클릭하세요.",
        },
    )

    routes = applicable_routes(response.json())
    assert "KISA_CALLER_ID_SPOOFING" in routes
    assert "KISA_SECURITY" in routes
    assert "VOICE_PHISHING_1394" in routes


def test_low_confidence_transfer_is_preserved_as_review_required() -> None:
    candidate = TransferCandidate(
        id="transfer-low-confidence",
        source_filename="transfer.png",
        bank="국민은행",
        account="123456789012",
        amount="300,000원",
        occurred_at="2026-09-03T14:32",
        counterparty="홍길동",
        confidence=0.55,
        evidence_lines=["계좌번호가 흐릿함"],
    )
    facts = build_case_facts(
        AnalyzeRequest(situation="victimized", answers={"financial_loss": "transfer"}),
        documents=[RawEvidence("evidence-transfer", "transfer.png", "이체 내역")],
        transfer_candidates=[candidate],
    )

    assert facts.transactions[0].account is not None
    assert facts.transactions[0].account.confidence == 0.55
    drafts = build_route_drafts(
        AnalyzeRequest(situation="victimized", answers={"financial_loss": "transfer"}),
        facts,
    )
    payment_stop = next(item for item in drafts if item.route_id == "FINANCIAL_PAYMENT_STOP")
    assert payment_stop.fields["사기이용 의심계좌"] == "123456789012 (확인 필요)"


def test_duplicate_transfer_screenshots_are_merged() -> None:
    candidates = [
        TransferCandidate(
            id="one",
            source_filename="one.png",
            bank="신한은행",
            account="110-123-456789",
            amount="500,000원",
            occurred_at="2026-09-03T14:32",
            counterparty="홍길동",
            confidence=0.82,
            evidence_lines=[],
        ),
        TransferCandidate(
            id="two",
            source_filename="two.png",
            bank="신한은행",
            account="110-123-456789",
            amount="500,000원",
            occurred_at="2026-09-03T14:32",
            counterparty="홍길동",
            confidence=0.97,
            evidence_lines=[],
        ),
    ]

    merged = dedupe_transfer_candidates(candidates)

    assert len(merged) == 1
    assert merged[0].id == "two"


def test_message_and_consumer_evidence_keep_semantic_fields() -> None:
    request = AnalyzeRequest(
        situation="victimized",
        channels=["message"],
        additional_info={"description": "환불을 요청했지만 처리되지 않았습니다."},
    )
    facts = build_case_facts(
        request,
        documents=[
            RawEvidence(
                "evidence-message",
                "message.png",
                "발신자: 경찰청 010-1234-5678\n2026.09.03 14:32\n계좌로 송금하라고 했어요.",
            ),
            RawEvidence(
                "evidence-consumer",
                "order.png",
                "업체명: 예시상점\n상품명: 노트북\n주문번호: A-123\n결제금액: 500,000원\n환불 거절",
            ),
        ],
    )

    assert facts.messages[0].sender is not None
    assert facts.messages[0].phone_number is not None
    assert facts.messages[0].occurred_at is not None
    assert facts.consumer_transactions[0].business is not None
    assert facts.consumer_transactions[0].product_or_service is not None
    assert facts.consumer_transactions[0].order_number is not None
    assert facts.consumer_transactions[0].amount is not None
