from fastapi.testclient import TestClient

from app.main import app
from app.schemas import AnalyzeRequest, TransferCandidate
from app.services.case_facts import RawEvidence, build_case_facts, dedupe_transfer_candidates
from app.services.routing import build_route_drafts


client = TestClient(app)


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
    assert [draft["route_id"] for draft in body["route_drafts"]] == [
        "ECRM",
        "KISA_PRIVACY",
    ]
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
    privacy_route = next(
        route for route in response.json()["routing_analysis"]["routes"]
        if route["route_id"] == "KISA_PRIVACY"
    )
    assert privacy_route["label"] == "KISA 개인정보침해 신고·상담"


def test_exposing_identity_to_a_scammer_does_not_trigger_privacy_processor_report() -> None:
    response = client.post(
        "/api/analyze",
        json={
            "situation": "victimized",
            "channels": ["message"],
            "answers": {"exposed_info": ["identity_document"]},
            "additional_info": {
                "description": "사기범에게 신분증 사진을 보냈습니다.",
            },
        },
    )

    assert response.status_code == 200
    assert "KISA_PRIVACY" not in applicable_routes(response.json())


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
    ecrm = next(item for item in drafts if item.route_id == "ECRM")
    assert "123456789012 (확인 필요)" in ecrm.fields["상대방 정보"]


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
