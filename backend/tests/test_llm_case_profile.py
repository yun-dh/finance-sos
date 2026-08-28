from app.schemas import AnalyzeRequest
from app.services.case_profile import CaseProfile
from app.services.llm_case_profile import (
    LunaProfileEnricher,
    merge_profiles,
    response_output_text,
    sanitize_profile_input,
    validate_profile_suggestions,
)


def test_response_output_text_reads_rest_api_message_content() -> None:
    payload = {
        "output": [
            {"type": "reasoning", "content": []},
            {"type": "message", "content": [{"type": "output_text", "text": '{"suggestions": []}'}]},
        ]
    }

    assert response_output_text(payload) == '{"suggestions": []}'


def test_sanitize_profile_input_masks_sensitive_values() -> None:
    request = AnalyzeRequest(
        situation="suspicious",
        additional_info={"phone": "010-1234-5678"},
        ocr_text="검찰이라며 https://evil.example/?token=secret 로 오라고 했어요.",
    )

    text = sanitize_profile_input(request)

    assert "010-1234-5678" not in text
    assert "token=secret" not in text
    assert "검찰" in text


def test_validation_keeps_only_taxonomy_values_with_literal_evidence() -> None:
    text = "검찰이라고 하면서 안전계좌로 돈을 옮기라고 했어요."

    profile = validate_profile_suggestions(
        {
            "suggestions": [
                {"field": "impersonated_entity", "value": "law_enforcement", "evidence": "검찰이라고"},
                {"field": "requested_actions", "value": "transfer_money", "evidence": "돈을 옮기라고"},
                {"field": "victim_actions", "value": "transfer_completed", "evidence": "돈을 옮기라고"},
                {"field": "lure", "value": "high_return", "evidence": "원금 보장"},
                {"field": "fraud_family", "value": "invented", "evidence": "검찰"},
            ]
        },
        text,
    )

    assert profile.impersonated_entity == ("law_enforcement",)
    assert profile.requested_actions == ("transfer_money",)
    assert not profile.victim_actions
    assert not profile.lure
    assert not profile.fraud_family


def test_merge_profiles_never_removes_rule_based_values() -> None:
    base = CaseProfile(impersonated_entity=("financial_institution",))
    supplement = CaseProfile(requested_actions=("transfer_money",))

    merged = merge_profiles(base, supplement)

    assert merged.impersonated_entity == ("financial_institution",)
    assert merged.requested_actions == ("transfer_money",)


def test_enricher_skips_network_when_api_key_is_missing(monkeypatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    request = AnalyzeRequest(situation="suspicious", ocr_text="검찰이라고 했어요")

    result = LunaProfileEnricher().enrich(request)

    assert result == CaseProfile()
