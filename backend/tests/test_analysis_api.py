import pytest
from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


@pytest.mark.parametrize(
    ("trade_status", "expected_risk"),
    (
        ("seller_off_platform", "caution"),
        ("payment_sent", "urgent"),
        ("delivery_missing", "urgent"),
        ("seller_disappeared", "urgent"),
    ),
)
def test_online_trade_status_uses_safety_risk_mapping(
    trade_status: str,
    expected_risk: str,
) -> None:
    response = client.post(
        "/api/analyze",
        json={
            "situation": "suspicious",
            "channels": ["social_trade"],
            "answers": {"trade_status": [trade_status]},
        },
    )

    assert response.status_code == 200
    assert response.json()["risk_level"] == expected_risk


@pytest.mark.parametrize(
    "trade_status",
    ("payment_sent", "delivery_missing", "seller_disappeared"),
)
def test_urgent_online_trade_prioritizes_financial_and_evidence_actions(
    trade_status: str,
) -> None:
    response = client.post(
        "/api/analyze",
        json={
            "situation": "suspicious",
            "channels": ["social_trade"],
            "answers": {"trade_status": [trade_status]},
        },
    )

    assert response.status_code == 200
    actions = response.json()["actions"]
    assert actions[0]["title"] == "거래 금융회사에 즉시 연락하기"
    assert any(
        "online_trade" in source["action_topics"]
        for action in actions
        for source in action["sources"]
    )
    assert any(
        "police_evidence" in source["action_topics"]
        for action in actions
        for source in action["sources"]
    )


def test_health_endpoint_returns_ok() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_analyze_returns_structured_guidance_for_transfer() -> None:
    response = client.post(
        "/api/analyze",
        json={
            "situation": "victimized",
            "answers": {
                "transfer": "네, 보냈어요",
                "personal_info": "네, 입력했어요",
            },
            "has_attachment": True,
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["risk_level"] == "urgent"
    assert body["summary"]
    assert body["signals"]
    assert isinstance(body["similar_cases"], list)
    assert body["actions"]
    assert body["disclaimer"]


def test_victimized_remote_control_is_urgent() -> None:
    response = client.post(
        "/api/analyze",
        json={
            "situation": "victimized",
            "answers": {
                "app_action": ["installed", "permission_allowed", "remote_control"],
                "device_status": "phone_abnormal",
            },
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["risk_level"] == "urgent"
    assert any("접근" in signal["title"] for signal in body["signals"])


def test_victimized_remote_control_prioritizes_financial_company_contact() -> None:
    response = client.post(
        "/api/analyze",
        json={
            "situation": "victimized",
            "answers": {
                "app_action": ["permission_allowed", "remote_control"],
            },
        },
    )

    assert response.status_code == 200
    assert response.json()["actions"][0]["title"] == "거래 금융회사에 즉시 연락하기"


def test_victimized_actions_include_steps_and_official_sources() -> None:
    response = client.post(
        "/api/analyze",
        json={
            "situation": "victimized",
            "answers": {"financial_loss": "transfer"},
        },
    )

    assert response.status_code == 200
    actions = response.json()["actions"]
    assert actions[0]["steps"]
    assert actions[0]["contact"] == "전기통신금융사기 통합대응단 1394"
    assert actions[0]["sources"]
    assert actions[0]["sources"][0]["source_url"].startswith("https://")
    assert actions[0]["sources"][0]["document_id"]
    assert actions[0]["sources"][0]["chunk_id"]
    assert actions[0]["sources"][0]["action_topics"]
    assert any("이체" in step or "결제" in step for step in actions[0]["steps"])
    assert any("이체내역서" in step for step in actions[1]["steps"])


@pytest.mark.parametrize(
    ("payload", "expected_topic"),
    (
        ({"situation": "victimized", "answers": {"financial_loss": "transfer"}}, "transfer_stop"),
        ({"situation": "victimized", "answers": {"financial_loss": "payment"}}, "card_payment"),
        ({"situation": "victimized", "answers": {"exposed_info": ["credentials"]}}, "credential_exposure"),
        ({"situation": "victimized", "answers": {"exposed_info": ["identity_document"]}}, "identity_exposure"),
        ({"situation": "victimized", "answers": {"app_action": ["remote_control"]}}, "malicious_app"),
        ({"situation": "suspicious", "channels": ["message"], "answers": {"digital_action": ["link_clicked"]}}, "smishing_quishing"),
        ({"situation": "suspicious", "channels": ["social_trade"], "answers": {"trade_status": ["payment_sent"]}}, "online_trade"),
        ({"situation": "victimized", "ocr_text": "신고할 이체내역서와 대화내역"}, "police_evidence"),
    ),
)
def test_analyze_routes_representative_requests_to_complete_official_sources(
    payload: dict,
    expected_topic: str,
) -> None:
    response = client.post("/api/analyze", json=payload)

    assert response.status_code == 200
    sources = [
        source
        for action in response.json()["actions"]
        for source in action["sources"]
    ]
    assert sources
    assert any(expected_topic in source["action_topics"] for source in sources)
    assert all(source["document_id"] for source in sources)
    assert all(source["chunk_id"] for source in sources)
    assert all(source["action_topics"] for source in sources)
    assert all(source["source_url"].startswith("https://") for source in sources)


def test_victimized_financial_action_prioritizes_financial_guidance_source() -> None:
    response = client.post(
        "/api/analyze",
        json={
            "situation": "victimized",
            "answers": {"financial_loss": "transfer"},
        },
    )

    assert response.status_code == 200
    first_source = response.json()["actions"][0]["sources"][0]
    assert "transfer_stop" in first_source["action_topics"]


def test_analyze_rejects_unknown_situation() -> None:
    response = client.post(
        "/api/analyze",
        json={"situation": "unknown", "answers": {}},
    )

    assert response.status_code == 422


def test_analyze_uses_selected_contact_channel() -> None:
    response = client.post(
        "/api/analyze",
        json={
            "situation": "suspicious",
            "channel": "phone",
            "answers": {},
            "additional_info": {
                "phone": "010-0000-0000",
                "description": "은행 직원이라고 소개했어요.",
            },
        },
    )

    assert response.status_code == 200
    assert any(
        signal["title"] == "전화로 연락을 받았어요"
        for signal in response.json()["signals"]
    )


def test_analyze_uses_all_selected_contact_channels() -> None:
    response = client.post(
        "/api/analyze",
        json={
            "situation": "suspicious",
            "channels": ["message", "phone"],
            "answers": {},
            "additional_info": {"phone": "010-0000-0000"},
            "attachment_count": 2,
        },
    )

    assert response.status_code == 200
    titles = {signal["title"] for signal in response.json()["signals"]}
    assert "문자나 메신저로 연락을 받았어요" in titles
    assert "전화로 연락을 받았어요" in titles


def test_analyze_interprets_case_based_multi_answers() -> None:
    response = client.post(
        "/api/analyze",
        json={
            "situation": "suspicious",
            "channels": ["message", "phone"],
            "answers": {
                "financial_loss": "transfer",
                "exposed_info": ["identity_document", "verification_code"],
                "requested_action": ["transfer_or_withdrawal", "secrecy_or_isolation"],
                "digital_action": ["link_clicked"],
                "caller_claim": "law_enforcement",
                "additional_demand": "yes",
            },
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["risk_level"] == "urgent"
    titles = {signal["title"] for signal in body["signals"]}
    assert "금전 피해가 발생했어요" in titles
    assert "민감한 정보가 노출되었을 수 있어요" in titles


def test_analyze_returns_official_sources_for_combined_ocr_and_answers() -> None:
    response = client.post(
        "/api/analyze",
        json={
            "situation": "suspicious",
            "channels": ["message"],
            "answers": {
                "requested_action": ["app_or_remote", "transfer_or_withdrawal"],
            },
            "ocr_text": "안전계좌로 송금하고 앱을 설치하라는 링크입니다.",
        },
    )

    assert response.status_code == 200
    similar_cases = response.json()["similar_cases"]
    assert similar_cases
    assert any(case["source_url"].startswith("https://") for case in similar_cases)


def test_suspicious_actions_include_concrete_steps_and_official_sources() -> None:
    response = client.post(
        "/api/analyze",
        json={
            "situation": "suspicious",
            "channels": ["web_qr"],
            "answers": {"digital_action": ["qr_scanned"]},
        },
    )

    assert response.status_code == 200
    actions = response.json()["actions"]
    assert actions[0]["steps"]
    assert actions[0]["sources"]
    assert "118" in " ".join(actions[0]["steps"])


def test_transfer_action_uses_transfer_sources_and_current_integrated_contact() -> None:
    response = client.post(
        "/api/analyze",
        json={
            "situation": "victimized",
            "answers": {"financial_loss": "transfer"},
        },
    )

    assert response.status_code == 200
    first_action = response.json()["actions"][0]
    assert "1394" in first_action["contact"]
    assert first_action["sources"]
    assert all(
        "transfer_stop" in source["action_topics"]
        for source in first_action["sources"]
    )


def test_qr_action_uses_smishing_guidance_and_118_step() -> None:
    response = client.post(
        "/api/analyze",
        json={
            "situation": "suspicious",
            "channels": ["web_qr"],
            "answers": {"digital_action": ["qr_scanned"]},
        },
    )

    assert response.status_code == 200
    action = response.json()["actions"][0]
    assert any("118" in step for step in action["steps"])
    assert all(
        "smishing_quishing" in source["action_topics"]
        for source in action["sources"]
    )


def test_loan_fee_request_uses_loan_guidance_on_verification_action() -> None:
    response = client.post(
        "/api/analyze",
        json={
            "situation": "suspicious",
            "channels": ["phone"],
            "answers": {"requested_action": ["upfront_fee"]},
        },
    )

    assert response.status_code == 200
    verification_action = next(
        action for action in response.json()["actions"]
        if action["title"] == "공식 기관에 직접 확인하기"
    )
    assert verification_action["sources"]
    assert all(
        "loan_fee" in source["action_topics"]
        for source in verification_action["sources"]
    )


def test_analyze_returns_case_flow_and_match_reasons() -> None:
    response = client.post(
        "/api/analyze",
        json={
            "situation": "suspicious",
            "channels": ["message"],
            "answers": {"digital_action": ["link_clicked"]},
            "ocr_text": "택배 배송조회 링크를 눌렀어요.",
        },
    )

    assert response.status_code == 200
    case = response.json()["similar_cases"][0]
    assert case.get("case_id")
    assert case.get("flow")
    assert case.get("matched_features")
