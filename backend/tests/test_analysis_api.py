from fastapi.testclient import TestClient

from app.main import app
from app.schemas import ExternalLookup, ExternalPhoneResult, ExternalURLResult
from app.services import analysis as analysis_service
from app.services.case_profile import CaseProfile
from app.services.official_case_search import ExternalOfficialCase


client = TestClient(app)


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
    assert body["situation_summary"]
    assert body["signals"]
    assert isinstance(body["similar_cases"], list)
    assert body["actions"]
    assert body["disclaimer"]


def test_analyze_returns_external_lookup_results_after_consent(monkeypatch) -> None:
    captured: dict[str, str] = {}

    def fake_lookup(request, *, raw_ocr_text: str = "", client=None):
        captured["raw_ocr_text"] = raw_ocr_text
        return ExternalLookup(
            consented=True,
            urls=[
                ExternalURLResult(
                    display_value="https://evil.example/…",
                    status="detected",
                    threat_types=["SOCIAL_ENGINEERING"],
                    provider="Google Web Risk",
                )
            ],
        )

    monkeypatch.setattr(analysis_service, "lookup_external_targets", fake_lookup)
    response = client.post(
        "/api/analyze",
        json={
            "situation": "suspicious",
            "additional_info": {"url": "https://evil.example/login"},
            "external_lookup_consent": True,
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["external_lookup"]["consented"] is True
    assert body["external_lookup"]["urls"][0]["status"] == "detected"
    assert body["risk_level"] == "caution"
    assert any("위험 URL" in signal["title"] for signal in body["signals"])
    assert captured["raw_ocr_text"] == ""


def test_official_phone_without_other_risk_signals_does_not_raise_caution(monkeypatch) -> None:
    def fake_lookup(request, *, raw_ocr_text: str = "", client=None):
        return ExternalLookup(
            consented=True,
            phones=[
                ExternalPhoneResult(
                    display_value="1588-****",
                    status="official_match",
                    provider="공식 고객센터 안내",
                    organization="㈜케이비국민카드",
                    verification_method="local_registry",
                )
            ],
        )

    monkeypatch.setattr(analysis_service, "lookup_external_targets", fake_lookup)
    response = client.post(
        "/api/analyze",
        json={
            "situation": "suspicious",
            "channels": ["phone"],
            "additional_info": {"phone": "15881688"},
            "external_lookup_consent": True,
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["risk_level"] == "unclear"
    assert body["summary"] == "공식 대표번호와 일치해요"
    assert not any("전화로 연락" in signal["title"] for signal in body["signals"])


def test_analyze_does_not_return_external_lookup_when_consent_is_missing() -> None:
    response = client.post(
        "/api/analyze",
        json={
            "situation": "suspicious",
            "additional_info": {"url": "https://example.com"},
            "external_lookup_consent": False,
        },
    )

    assert response.status_code == 200
    assert response.json()["external_lookup"] == {
        "consented": False,
        "urls": [],
        "phones": [],
    }


def test_external_official_case_fallback_runs_only_when_internal_case_is_missing(monkeypatch) -> None:
    calls = {"external": 0}

    monkeypatch.setattr(analysis_service.case_retriever, "search", lambda request, top_k, query_profile=None: [])
    monkeypatch.setattr(analysis_service.profile_enricher, "enrich", lambda request: CaseProfile())

    def fake_search(profile):
        calls["external"] += 1
        return [
            ExternalOfficialCase(
                title="공식 외부 사례",
                description="공식기관 원문에 나온 사례입니다.",
                source_url="https://ecrm.police.go.kr/minwon/crs/quick/cyber1",
                institution="경찰청 사이버범죄 신고시스템",
                published_at="",
                similar_reasons=("온라인 거래 사기",),
            )
        ]

    monkeypatch.setattr(analysis_service.official_case_search, "search", fake_search)
    response = client.post(
        "/api/analyze",
        json={"situation": "suspicious", "external_lookup_consent": True, "additional_info": {"description": "중고거래 판매자가 입금을 요구했어요"}},
    )

    assert response.status_code == 200
    assert calls["external"] == 1
    assert response.json()["similar_cases"][0]["origin"] == "external_official_search"


def test_internal_case_prevents_external_official_case_fallback(monkeypatch) -> None:
    class InternalResult:
        case_id = "internal"
        title = "내부 공식 사례"
        description = "내부 사례"
        flow = ()
        matched_features = ()
        source_type = "공식 자료"
        source_url = "https://fsc.go.kr/case"
        institution = "금융위원회"
        published_at = "2026-01-01"
        similarity = 0.8

    monkeypatch.setattr(analysis_service.case_retriever, "search", lambda request, top_k, query_profile=None: [InternalResult()])
    monkeypatch.setattr(analysis_service.official_case_search, "search", lambda profile: (_ for _ in ()).throw(AssertionError("must not search")))
    response = client.post("/api/analyze", json={"situation": "suspicious", "external_lookup_consent": True})

    assert response.status_code == 200
    assert response.json()["similar_cases"][0]["origin"] == "internal_catalog"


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


def test_victimized_remote_control_prioritizes_118_device_protection() -> None:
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
    actions = response.json()["actions"]
    assert len(actions) == 1
    assert actions[0]["title"] == "휴대폰 네트워크를 끄고 118 상담하기"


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
    assert len(actions) == 1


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


def test_contact_channel_alone_does_not_create_a_risk_signal() -> None:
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
    body = response.json()
    assert body["risk_level"] == "unclear"
    assert not any("전화로 연락" in signal["title"] for signal in body["signals"])


def test_multiple_contact_channels_alone_do_not_raise_risk() -> None:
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
    body = response.json()
    assert body["risk_level"] == "unclear"
    assert not any("연락을 받았어요" in signal["title"] for signal in body["signals"])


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


def test_transfer_returns_only_the_financial_company_priority_action() -> None:
    response = client.post(
        "/api/analyze",
        json={
            "situation": "victimized",
            "answers": {"financial_loss": "transfer"},
        },
    )

    assert response.status_code == 200
    actions = response.json()["actions"]
    assert len(actions) == 1
    assert actions[0]["title"] == "거래 금융회사에 즉시 연락하기"


def test_remote_control_returns_only_the_118_priority_action() -> None:
    response = client.post(
        "/api/analyze",
        json={
            "situation": "victimized",
            "answers": {"app_action": ["installed", "permission_allowed", "remote_control"]},
        },
    )

    assert response.status_code == 200
    actions = response.json()["actions"]
    assert len(actions) == 1
    assert actions[0]["title"] == "휴대폰 네트워크를 끄고 118 상담하기"


def test_sensitive_information_exposure_returns_only_the_protection_action() -> None:
    response = client.post(
        "/api/analyze",
        json={
            "situation": "victimized",
            "answers": {"exposed_info": ["credentials", "verification_code"]},
        },
    )

    assert response.status_code == 200
    actions = response.json()["actions"]
    assert len(actions) == 1
    assert actions[0]["title"] == "금융회사 공식 채널에서 인증수단 조치하기"


def test_victimized_online_trade_returns_only_the_evidence_preservation_action() -> None:
    response = client.post(
        "/api/analyze",
        json={
            "situation": "victimized",
            "channels": ["social_trade"],
            "answers": {},
        },
    )

    assert response.status_code == 200
    actions = response.json()["actions"]
    assert len(actions) == 1
    assert actions[0]["title"] == "거래 증빙을 보존하고 신고를 준비하기"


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


def test_loan_fee_request_uses_loan_guidance_on_the_single_priority_action() -> None:
    response = client.post(
        "/api/analyze",
        json={
            "situation": "suspicious",
            "channels": ["phone"],
            "answers": {"requested_action": ["upfront_fee"]},
        },
    )

    assert response.status_code == 200
    actions = response.json()["actions"]
    assert len(actions) == 1
    priority_action = actions[0]
    assert priority_action["title"] == "링크·앱 사용을 멈추고 공식 번호로 확인하기"
    assert priority_action["sources"]
    assert all(
        "loan_fee" in source["action_topics"]
        for source in priority_action["sources"]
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


def test_explicit_no_loss_answer_is_not_overridden_by_ocr_wording() -> None:
    response = client.post(
        "/api/analyze",
        json={
            "situation": "suspicious",
            "channels": ["message"],
            "answers": {
                "financial_loss": "none",
                "exposed_info": ["none"],
            },
            "ocr_text": "송금 완료 후 신분증을 입력했어요.",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["risk_level"] != "urgent"
    assert all(
        signal["title"] != "금전 피해가 발생했어요"
        for signal in body["signals"]
    )


def test_link_in_ocr_is_not_treated_as_a_confirmed_user_click() -> None:
    response = client.post(
        "/api/analyze",
        json={
            "situation": "suspicious",
            "channels": ["message"],
            "answers": {
                "financial_loss": "none",
                "exposed_info": ["none"],
                "digital_action": ["none"],
            },
            "ocr_text": "배송 조회 링크입니다. https://example.com",
        },
    )

    assert response.status_code == 200
    assert all(
        signal["title"] != "링크·QR·앱 관련 행동이 있었어요"
        for signal in response.json()["signals"]
    )
