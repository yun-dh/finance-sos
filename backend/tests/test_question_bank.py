import json
from pathlib import Path

from app.main import app
from app.services.case_profile import CASE_PROFILE_FIELDS
from app.services.question_bank import QUESTION_BANK, build_profile_for_request, select_next_question
from app.schemas import TriageNextRequest
from fastapi.testclient import TestClient


client = TestClient(app)
TAXONOMY_PATH = Path(__file__).parents[1] / "data" / "cases" / "fraud_taxonomy.json"


def test_question_bank_starts_with_safety_question() -> None:
    request = TriageNextRequest(
        situation="suspicious",
        channels=["message"],
    )

    selection = select_next_question(request)

    assert selection.question is not None
    assert selection.question.id == "financial_loss"
    assert selection.question.target_fields == (
        "victim_actions",
        "compromise_states",
        "payment_methods",
    )


def test_every_question_offers_unknown_and_free_description_without_not_applicable() -> None:
    for question in QUESTION_BANK.questions:
        option_ids = {option.id for option in question.options}
        assert {"unknown", "free_description"}.issubset(option_ids), question.id
        assert "not_applicable" not in option_ids, question.id


def test_questions_do_not_expose_duplicate_option_labels() -> None:
    for question in QUESTION_BANK.questions:
        labels = [option.label for option in question.options if option.visible]
        assert len(labels) == len(set(labels)), question.id


def test_question_bank_profile_updates_use_taxonomy_values() -> None:
    taxonomy = json.loads(TAXONOMY_PATH.read_text(encoding="utf-8"))
    allowed_values = {
        field: set(definition["values"])
        for field, definition in taxonomy["fields"].items()
    }

    assert tuple(allowed_values) == CASE_PROFILE_FIELDS
    for question in QUESTION_BANK.questions:
        for option in question.options:
            for field, values in option.profile_updates.items():
                assert set(values).issubset(allowed_values[field]), (
                    question.id,
                    option.id,
                    field,
                    set(values).difference(allowed_values[field]),
                )


def test_question_bank_uses_answers_to_choose_the_next_missing_profile_dimension() -> None:
    request = TriageNextRequest(
        situation="suspicious",
        channels=["message"],
        answers={"financial_loss": "none"},
        asked_question_ids=["financial_loss"],
    )

    selection = select_next_question(request)

    assert selection.question is not None
    assert selection.question.id == "exposed_info"


def test_question_bank_skips_dimensions_known_from_ocr_and_answers() -> None:
    request = TriageNextRequest(
        situation="suspicious",
        channels=["phone"],
        answers={
            "financial_loss": "none",
            "exposed_info": "none",
        },
        asked_question_ids=["financial_loss", "exposed_info"],
        ocr_text="경찰을 사칭해 긴급하다고 하면서 안전계좌로 송금하라고 했어요.",
    )

    profile = build_profile_for_request(request)
    selection = select_next_question(request)

    assert "law_enforcement" in profile.impersonated_entity
    assert "transfer_money" in profile.requested_actions
    assert "time_pressure" in profile.urgency_tactics
    assert selection.question is None
    assert selection.triage_complete is True


def test_question_bank_requires_device_status_after_app_action() -> None:
    request = TriageNextRequest(
        situation="victimized",
        channels=["app"],
        answers={
            "financial_loss": "none",
            "exposed_info": "none",
            "requested_action": ["app_or_remote"],
            "app_action": ["installed"],
        },
        asked_question_ids=[
            "financial_loss",
            "exposed_info",
            "requested_action",
            "app_action",
        ],
    )

    selection = select_next_question(request)

    assert selection.question is not None
    assert selection.question.id == "device_status"


def test_triage_endpoint_returns_profile_and_next_question() -> None:
    response = client.post(
        "/api/triage/next",
        json={
            "situation": "suspicious",
            "channels": ["message"],
            "answers": {},
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["triage_complete"] is False
    assert body["next_question"]["id"] == "financial_loss"
    assert "victim_actions" in body["next_question"]["target_fields"]
    assert set(body["profile"]["contact_channels"]) == {"sms", "messenger"}


def test_triage_endpoint_can_finish_after_relevant_questions_are_answered() -> None:
    response = client.post(
        "/api/triage/next",
        json={
            "situation": "victimized",
            "channels": ["other"],
            "answers": {
                "financial_loss": "transfer",
                "exposed_info": "none",
                "requested_action": ["transfer_or_withdrawal"],
                "lure": ["asset_protection"],
                "urgency_tactics": ["time_pressure"],
            },
            "asked_question_ids": [
                "financial_loss",
                "exposed_info",
                "requested_action",
                "lure",
                "urgency_tactics",
            ],
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["triage_complete"] is True
    assert body["next_question"] is None
    assert "transfer_completed" in body["profile"]["victim_actions"]
    assert "bank_transfer" in body["profile"]["payment_methods"]


def test_message_channel_without_digital_evidence_does_not_ask_digital_action() -> None:
    request = TriageNextRequest(
        situation="suspicious",
        channels=["message"],
        answers={
            "financial_loss": "none",
            "exposed_info": "none",
            "requested_action": ["none"],
        },
        asked_question_ids=["financial_loss", "exposed_info", "requested_action"],
    )

    selection = select_next_question(request)

    assert selection.question is not None
    assert selection.question.id == "caller_claim"


def test_link_request_in_ocr_requires_confirmation_of_the_users_action() -> None:
    request = TriageNextRequest(
        situation="suspicious",
        channels=["message"],
        answers={
            "financial_loss": "none",
            "exposed_info": "none",
        },
        asked_question_ids=["financial_loss", "exposed_info"],
        ocr_text="택배 배송 조회 링크를 클릭하세요. https://example.com",
    )

    selection = select_next_question(request)

    assert selection.question is not None
    assert selection.question.id == "digital_action"


def test_user_state_questions_are_not_skipped_by_ocr() -> None:
    request = TriageNextRequest(
        situation="suspicious",
        channels=["message"],
        ocr_text="송금 완료 후 신분증을 입력했어요.",
    )

    selection = select_next_question(request)

    assert selection.question is not None
    assert selection.question.id == "financial_loss"


def test_app_channel_asks_app_question_without_duplicate_digital_question() -> None:
    request = TriageNextRequest(
        situation="suspicious",
        channels=["app"],
        answers={
            "financial_loss": "none",
            "exposed_info": "none",
            "requested_action": ["none"],
        },
        asked_question_ids=["financial_loss", "exposed_info", "requested_action"],
    )

    selection = select_next_question(request)

    assert selection.question is not None
    assert selection.question.id == "app_action"


def test_app_action_is_confirmed_even_when_ocr_suggests_an_installation() -> None:
    request = TriageNextRequest(
        situation="suspicious",
        channels=["app"],
        answers={
            "financial_loss": "none",
            "exposed_info": "none",
        },
        asked_question_ids=["financial_loss", "exposed_info"],
        ocr_text="안내받은 앱을 설치했어요.",
    )

    selection = select_next_question(request)

    assert selection.question is not None
    assert selection.question.id == "app_action"


def test_web_qr_channel_does_not_ask_for_a_caller_identity() -> None:
    request = TriageNextRequest(
        situation="suspicious",
        channels=["web_qr"],
        answers={
            "financial_loss": "none",
            "exposed_info": "none",
            "requested_action": ["none"],
            "digital_action": ["none"],
        },
        asked_question_ids=[
            "financial_loss",
            "exposed_info",
            "requested_action",
            "digital_action",
        ],
    )

    selection = select_next_question(request)

    assert selection.question is None
    assert selection.triage_complete is True


def test_trade_identity_does_not_replace_the_trade_status_question() -> None:
    request = TriageNextRequest(
        situation="suspicious",
        channels=["social_trade"],
        answers={
            "financial_loss": "none",
            "exposed_info": "none",
            "requested_action": ["none"],
            "caller_claim": "trade_seller",
        },
        asked_question_ids=[
            "financial_loss",
            "exposed_info",
            "requested_action",
            "caller_claim",
        ],
    )

    selection = select_next_question(request)

    assert selection.question is not None
    assert selection.question.id == "trade_status"


def test_profile_enrichment_questions_are_not_shown_in_the_minimal_flow() -> None:
    request = TriageNextRequest(
        situation="suspicious",
        channels=["phone"],
        answers={
            "financial_loss": "none",
            "exposed_info": "none",
            "requested_action": ["transfer_or_withdrawal"],
            "caller_claim": "unknown",
        },
        asked_question_ids=[
            "financial_loss",
            "exposed_info",
            "requested_action",
            "caller_claim",
        ],
    )

    selection = select_next_question(request)

    assert selection.question is None
    assert selection.triage_complete is True


def test_ocr_request_wording_does_not_create_a_victim_action() -> None:
    request = TriageNextRequest(
        situation="suspicious",
        channels=["phone"],
        answers={"financial_loss": "none"},
        ocr_text="원격제어를 허용하고 송금을 완료하세요.",
    )

    profile = build_profile_for_request(request)

    assert profile.victim_actions == ()
    assert profile.compromise_states == ()


def test_device_status_is_not_asked_after_user_denies_app_installation() -> None:
    request = TriageNextRequest(
        situation="suspicious",
        channels=["phone"],
        answers={
            "financial_loss": "none",
            "exposed_info": "none",
            "caller_claim": "unknown",
            "app_action": ["not_installed"],
        },
        asked_question_ids=[
            "financial_loss",
            "exposed_info",
            "caller_claim",
            "app_action",
        ],
        ocr_text="앱을 설치하고 원격제어를 허용하세요.",
    )

    selection = select_next_question(request)

    assert selection.question is None
    assert selection.triage_complete is True
