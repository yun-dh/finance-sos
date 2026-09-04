import json
from pathlib import Path

import pytest

from app.schemas import (
    ALLOWED_ACTION_IDS,
    AnalyzeRequest,
    ExternalLookup,
    ExternalPhoneResult,
    ExternalURLResult,
)
from app.services.action_plan import (
    ACTION_TEMPLATES,
    ActionCandidate,
    ResponseFacts,
    _build_candidates,
    build_action_plan,
    derive_response_facts,
)
from app.services.knowledge_catalog import ALLOWED_GUIDANCE_TOPICS
from app.services.official_contacts import (
    ContactRegistryValidationError,
    contacts_for,
    load_official_contacts,
)


EXPECTED_CONTACT_IDS = {
    "transaction_financial_company",
    "police_112",
    "integrated_1394",
    "kisa_118",
    "fss_1332",
    "ecrm",
    "fine_privacy_exposure",
    "payinfo_account_stop",
    "msafer",
}


def test_official_contact_registry_contains_the_approved_ids() -> None:
    records = load_official_contacts()

    assert set(records) == EXPECTED_CONTACT_IDS
    assert contacts_for(("transaction_financial_company", "police_112"))[1].href == "tel:112"


def test_every_action_id_has_a_complete_reviewed_template() -> None:
    official_contact_ids = set(load_official_contacts())

    assert set(ACTION_TEMPLATES) == ALLOWED_ACTION_IDS
    for template in ACTION_TEMPLATES.values():
        assert template.title.strip()
        assert template.description.strip()
        assert template.steps
        assert all(step.strip() for step in template.steps)
        assert set(template.allowed_contact_ids).issubset(official_contact_ids)
        assert set(template.allowed_topics).issubset(ALLOWED_GUIDANCE_TOPICS)


def test_contact_registry_rejects_duplicate_ids(tmp_path: Path) -> None:
    path = tmp_path / "contacts.json"
    record = {
        "contact_id": "police_112",
        "kind": "phone",
        "label": "경찰 긴급신고",
        "value": "112",
        "role": "금전 피해가 발생했거나 진행 중일 때",
        "href": "tel:112",
        "source_url": "https://www.fsc.go.kr/no010101/86271",
        "verified_at": "2026-08-30",
    }
    path.write_text(json.dumps([record, record], ensure_ascii=False), encoding="utf-8")

    with pytest.raises(ContactRegistryValidationError, match="duplicate_contact_id"):
        load_official_contacts(path)


@pytest.mark.parametrize(
    ("field", "value", "code"),
    [
        ("href", "tel:1180", "phone_href_mismatch"),
        ("source_url", "http://example.com", "invalid_source_url"),
        ("verified_at", "2026/08/30", "invalid_verified_at"),
    ],
)
def test_contact_registry_rejects_invalid_verified_fields(
    tmp_path: Path,
    field: str,
    value: str,
    code: str,
) -> None:
    path = tmp_path / "contacts.json"
    record = {
        "contact_id": "kisa_118",
        "kind": "phone",
        "label": "KISA 인터넷 침해 상담",
        "value": "118",
        "role": "스미싱·악성 앱·인터넷 침해 상담",
        "href": "tel:118",
        "source_url": "https://www.kisa.or.kr/1020601",
        "verified_at": "2026-08-30",
    }
    record[field] = value
    path.write_text(json.dumps([record], ensure_ascii=False), encoding="utf-8")

    with pytest.raises(ContactRegistryValidationError, match=code):
        load_official_contacts(path)


def test_derive_response_facts_keeps_explicit_no_loss_over_ocr_wording() -> None:
    request = AnalyzeRequest(
        situation="suspicious",
        answers={"financial_loss": "none", "exposed_info": ["none"]},
        ocr_text="송금 완료, 인증번호 입력 완료",
    )

    facts = derive_response_facts(request, ExternalLookup())

    assert facts.financial_loss_types == ()
    assert facts.credential_exposed is False
    assert facts.identity_exposed is False
    assert facts.suspicious_payment_request is False


def test_derive_response_facts_separates_request_from_completed_transfer() -> None:
    request = AnalyzeRequest(
        situation="suspicious",
        answers={
            "financial_loss": "none",
            "requested_action": ["transfer_or_withdrawal"],
        },
    )

    facts = derive_response_facts(request, ExternalLookup())

    assert facts.financial_loss_types == ()
    assert facts.suspicious_payment_request is True


@pytest.mark.parametrize(
    ("answer_value", "expected_loss_type"),
    [
        ("cash_delivered", "cash_or_asset"),
        ("voucher_sent", "cash_or_asset"),
        ("crypto_transferred", "cash_or_asset"),
    ],
)
def test_derive_response_facts_recognizes_visible_asset_loss_options(
    answer_value: str,
    expected_loss_type: str,
) -> None:
    request = AnalyzeRequest(
        situation="victimized",
        answers={"financial_loss": answer_value},
    )

    facts = derive_response_facts(request, ExternalLookup())

    assert facts.financial_loss_types == (expected_loss_type,)


@pytest.mark.parametrize("answer_value", ["transfer_request", "cash_request"])
def test_derive_response_facts_recognizes_visible_payment_request_options(
    answer_value: str,
) -> None:
    request = AnalyzeRequest(
        situation="suspicious",
        answers={
            "financial_loss": "none",
            "requested_action": [answer_value],
        },
    )

    facts = derive_response_facts(request, ExternalLookup())

    assert facts.suspicious_payment_request is True


@pytest.mark.parametrize(
    "answer_value",
    [
        "law_enforcement_contact",
        "financial_institution_contact",
        "public_agency_contact",
        "family_contact",
    ],
)
def test_derive_response_facts_recognizes_visible_impersonation_options(
    answer_value: str,
) -> None:
    request = AnalyzeRequest(
        situation="suspicious",
        answers={"caller_claim": answer_value},
    )

    facts = derive_response_facts(request, ExternalLookup())

    assert facts.impersonation_suspected is True


def test_derive_response_facts_uses_direct_description_notes() -> None:
    request = AnalyzeRequest(
        situation="suspicious",
        answers={"requested_action": ["free_description"]},
        answer_notes={
            "requested_action": "검찰이라고 하며 안전계좌로 송금하라고 했어요",
        },
    )

    facts = derive_response_facts(request, ExternalLookup())

    assert facts.suspicious_payment_request is True
    assert facts.impersonation_suspected is True


def test_derive_response_facts_recognizes_request_language_without_marking_loss() -> None:
    request = AnalyzeRequest(
        situation="suspicious",
        answers={"financial_loss": "none"},
        ocr_text="보증금을 안전계좌로 송금해 주세요.",
    )

    facts = derive_response_facts(request, ExternalLookup())

    assert facts.financial_loss_types == ()
    assert facts.suspicious_payment_request is True


def test_derive_response_facts_collects_multi_risk_state() -> None:
    request = AnalyzeRequest(
        situation="victimized",
        answers={
            "financial_loss": ["transfer", "payment"],
            "exposed_info": ["identity_document", "verification_code"],
            "app_action": ["permission_allowed", "remote_control"],
            "trade_status": ["payment_sent", "delivery_missing"],
        },
    )

    facts = derive_response_facts(request, ExternalLookup())

    assert facts.financial_loss_types == ("transfer", "payment")
    assert facts.device_compromised is True
    assert facts.credential_exposed is True
    assert facts.identity_exposed is True
    assert facts.online_trade_state == ("payment_sent", "delivery_missing")
    assert facts.victimized is True


def test_derive_response_facts_uses_detected_external_url_as_a_digital_clue() -> None:
    lookup = ExternalLookup(
        consented=True,
        urls=[
            ExternalURLResult(
                display_value="https://example.invalid/…",
                status="detected",
                threat_types=["SOCIAL_ENGINEERING"],
                provider="Google Web Risk",
            )
        ],
    )

    facts = derive_response_facts(
        AnalyzeRequest(situation="suspicious"),
        lookup,
    )

    assert facts.malicious_url_detected is True
    assert facts.suspicious_digital_action is True


def test_known_clean_url_does_not_create_a_kisa_stop_action() -> None:
    lookup = ExternalLookup(
        consented=True,
        urls=[
            ExternalURLResult(
                display_value="https://program.example/…",
                status="not_detected",
                provider="Google Web Risk",
            )
        ],
    )
    request = AnalyzeRequest(
        situation="suspicious",
        channels=["web_qr"],
        answers={"digital_action": ["link_clicked"]},
    )

    ids = [
        item.action_id
        for item in _build_candidates(request, derive_response_facts(request, lookup))
    ]

    assert "stop_suspicious_link_or_app" not in ids
    assert ids == ["general_safe_verification"]


def test_app_install_request_is_not_suppressed_by_an_unflagged_url() -> None:
    lookup = ExternalLookup(
        consented=True,
        urls=[
            ExternalURLResult(
                display_value="https://program.example/…",
                status="not_detected",
                provider="Google Web Risk",
            )
        ],
    )
    request = AnalyzeRequest(
        situation="suspicious",
        answers={"requested_action": ["app_install_request"]},
    )

    ids = [
        item.action_id
        for item in _build_candidates(request, derive_response_facts(request, lookup))
    ]

    assert ids == ["stop_suspicious_link_or_app"]


def test_account_number_alone_does_not_create_identity_misuse_action() -> None:
    request = AnalyzeRequest(
        situation="suspicious",
        answers={"exposed_info": ["account_number"]},
    )

    ids = candidate_ids(request)

    assert "prevent_identity_misuse" not in ids
    assert ids == ["general_safe_verification"]


def test_public_phone_mentions_add_a_non_urgent_official_verification_action() -> None:
    lookup = ExternalLookup(
        consented=True,
        phones=[
            ExternalPhoneResult(
                display_value="070-****-1535",
                status="mentions_found",
                provider="NAVER API HUB",
                total=2,
            )
        ],
    )
    request = AnalyzeRequest(
        situation="suspicious",
        channels=["phone"],
    )

    candidates = _build_candidates(request, derive_response_facts(request, lookup))

    assert [(item.action_id, item.priority) for item in candidates] == [
        ("verify_impersonated_entity", "next")
    ]


def candidate_ids(request: AnalyzeRequest) -> list[str]:
    facts = derive_response_facts(request, ExternalLookup())
    return [item.action_id for item in _build_candidates(request, facts)]


def test_candidates_order_device_transfer_credentials_and_evidence() -> None:
    request = AnalyzeRequest(
        situation="victimized",
        answers={
            "financial_loss": "transfer",
            "exposed_info": ["credentials"],
            "app_action": ["permission_allowed", "remote_control"],
        },
    )

    assert candidate_ids(request) == [
        "isolate_compromised_device",
        "request_transfer_stop",
        "protect_credentials",
    ]


def test_candidates_merge_credentials_and_identity() -> None:
    request = AnalyzeRequest(
        situation="victimized",
        answers={"exposed_info": ["identity_document", "verification_code"]},
    )

    candidates = _build_candidates(
        request,
        derive_response_facts(request, ExternalLookup()),
    )

    assert [item.action_id for item in candidates] == [
        "protect_credentials_and_identity",
        "preserve_evidence_and_report",
    ]
    assert candidates[0].topics == ("credential_exposure", "identity_exposure")


def test_candidates_merge_multiple_financial_channels() -> None:
    request = AnalyzeRequest(
        situation="victimized",
        answers={"financial_loss": ["transfer", "payment"]},
    )

    candidates = _build_candidates(
        request,
        derive_response_facts(request, ExternalLookup()),
    )

    assert candidates[0].action_id == "secure_multiple_financial_channels"
    assert candidates[0].topics == ("transfer_stop", "card_payment")
    assert len(candidates) == 2


def test_candidates_absorb_link_stop_into_device_isolation() -> None:
    request = AnalyzeRequest(
        situation="victimized",
        answers={
            "digital_action": ["link_clicked"],
            "app_action": ["installed", "permission_allowed"],
        },
    )

    ids = candidate_ids(request)

    assert "isolate_compromised_device" in ids
    assert "stop_suspicious_link_or_app" not in ids


@pytest.mark.parametrize(
    ("trade_status", "expected_ids"),
    [
        (["seller_off_platform", "no_payment"], ["handle_online_trade_case"]),
        (["payment_sent"], ["request_transfer_stop", "handle_online_trade_case"]),
        (
            ["delivery_missing", "seller_disappeared"],
            ["handle_online_trade_case"],
        ),
    ],
)
def test_candidates_apply_online_trade_rules(
    trade_status: list[str],
    expected_ids: list[str],
) -> None:
    request = AnalyzeRequest(
        situation="victimized" if "payment_sent" in trade_status else "suspicious",
        channels=["social_trade"],
        answers={"trade_status": trade_status},
    )

    assert candidate_ids(request) == expected_ids


def test_candidates_do_not_invent_link_action_for_phone_loan_fee() -> None:
    request = AnalyzeRequest(
        situation="suspicious",
        channels=["phone"],
        answers={"financial_loss": "none", "requested_action": ["upfront_fee"]},
    )

    ids = candidate_ids(request)

    assert ids[0] == "stop_suspicious_payment_request"
    assert "stop_suspicious_link_or_app" not in ids


def test_candidates_do_not_add_unpaid_request_action_after_confirmed_transfer() -> None:
    request = AnalyzeRequest(
        situation="victimized",
        answers={
            "financial_loss": "transfer",
            "requested_action": ["transfer_or_withdrawal"],
        },
    )

    assert candidate_ids(request) == [
        "request_transfer_stop",
        "preserve_evidence_and_report",
    ]


def test_candidates_put_immediate_link_stop_before_evidence_preservation() -> None:
    request = AnalyzeRequest(
        situation="victimized",
        answers={
            "financial_loss": "none",
            "digital_action": ["link_clicked"],
        },
    )

    assert candidate_ids(request) == [
        "stop_suspicious_link_or_app",
        "preserve_evidence_and_report",
    ]


@pytest.mark.parametrize(
    ("analysis_request", "expected_action_id", "expected_contact_ids"),
    [
        (
            AnalyzeRequest(
                situation="victimized",
                answers={"financial_loss": "transfer"},
            ),
            "request_transfer_stop",
            ("transaction_financial_company",),
        ),
        (
            AnalyzeRequest(
                situation="victimized",
                answers={"financial_loss": "cash_delivered"},
            ),
            "stop_cash_or_asset_handoff",
            ("police_112",),
        ),
        (
            AnalyzeRequest(
                situation="suspicious",
                answers={"caller_claim": "law_enforcement_contact"},
            ),
            "verify_impersonated_entity",
            ("integrated_1394",),
        ),
        (
            AnalyzeRequest(
                situation="suspicious",
                channels=["social_trade"],
                answers={"trade_status": ["seller_off_platform"]},
            ),
            "handle_online_trade_case",
            ("ecrm",),
        ),
        (
            AnalyzeRequest(
                situation="suspicious",
                answers={"requested_action": ["app_install_request"]},
            ),
            "stop_suspicious_link_or_app",
            ("kisa_118",),
        ),
    ],
)
def test_primary_actions_show_only_the_most_relevant_institution(
    analysis_request: AnalyzeRequest,
    expected_action_id: str,
    expected_contact_ids: tuple[str, ...],
) -> None:
    candidates = _build_candidates(
        analysis_request,
        derive_response_facts(analysis_request, ExternalLookup()),
    )

    primary = candidates[0]
    assert primary.action_id == expected_action_id
    assert primary.contact_ids == expected_contact_ids


def test_evidence_preservation_does_not_show_an_institution() -> None:
    request = AnalyzeRequest(
        situation="victimized",
        answers={"financial_loss": "transfer"},
    )

    candidates = _build_candidates(
        request,
        derive_response_facts(request, ExternalLookup()),
    )

    evidence = next(
        item for item in candidates if item.action_id == "preserve_evidence_and_report"
    )
    assert evidence.contact_ids == ()


def test_same_institution_is_shown_only_on_its_first_action() -> None:
    request = AnalyzeRequest(
        situation="suspicious",
        answers={
            "caller_claim": "law_enforcement_contact",
            "requested_action": ["transfer_request"],
        },
    )

    candidates = _build_candidates(
        request,
        derive_response_facts(request, ExternalLookup()),
    )

    assert [item.action_id for item in candidates] == [
        "stop_suspicious_payment_request",
        "verify_impersonated_entity",
    ]
    assert [item.contact_ids for item in candidates] == [
        ("integrated_1394",),
        (),
    ]


def test_card_details_exposure_prioritizes_card_company_protection() -> None:
    request = AnalyzeRequest(
        situation="victimized",
        answers={
            "financial_loss": "none",
            "exposed_info": ["card_details"],
        },
    )

    candidates = _build_candidates(
        request,
        derive_response_facts(request, ExternalLookup()),
    )

    assert candidates[0].action_id == "secure_exposed_card"
    assert candidates[0].contact_ids == ("transaction_financial_company",)


def test_candidates_fall_back_to_one_general_action() -> None:
    request = AnalyzeRequest(
        situation="suspicious",
        answers={"financial_loss": "none"},
    )

    assert candidate_ids(request) == ["general_safe_verification"]


def test_source_lookup_failure_keeps_the_rule_action(monkeypatch) -> None:
    request = AnalyzeRequest(
        situation="victimized",
        answers={"financial_loss": "transfer"},
    )
    monkeypatch.setattr(
        "app.services.action_plan.knowledge_retriever.search",
        lambda *args, **kwargs: [],
    )

    actions = build_action_plan(request, ExternalLookup())

    assert actions[0].action_id == "request_transfer_stop"
    assert actions[0].sources == []
    assert [contact.contact_id for contact in actions[0].contacts] == [
        "transaction_financial_company",
    ]


def test_source_lookup_exception_keeps_actions_and_contacts(monkeypatch) -> None:
    def fail_lookup(*args, **kwargs):
        raise TimeoutError("synthetic source timeout")

    monkeypatch.setattr(
        "app.services.action_plan.knowledge_retriever.search",
        fail_lookup,
    )
    actions = build_action_plan(
        AnalyzeRequest(
            situation="victimized",
            answers={"financial_loss": "transfer"},
        ),
        ExternalLookup(),
    )

    assert [action.action_id for action in actions] == [
        "request_transfer_stop",
        "preserve_evidence_and_report",
    ]
    assert all(action.sources == [] for action in actions)
    assert actions[0].contacts[0].contact_id == "transaction_financial_company"


def test_composite_candidates_are_unique_and_capped_at_three() -> None:
    request = AnalyzeRequest(
        situation="victimized",
        answers={
            "financial_loss": "transfer",
            "exposed_info": ["identity_document", "verification_code"],
            "app_action": ["remote_control"],
            "requested_action": ["upfront_fee"],
            "caller_claim": "law_enforcement",
        },
    )

    ids = candidate_ids(request)

    assert len(ids) == 3
    assert len(ids) == len(set(ids))


def test_unexpected_candidate_failure_returns_minimum_safe_action(monkeypatch) -> None:
    def raise_failure(
        request: AnalyzeRequest,
        facts: ResponseFacts,
    ) -> list[ActionCandidate]:
        raise RuntimeError("synthetic planner failure")

    monkeypatch.setattr("app.services.action_plan._build_candidates", raise_failure)

    actions = build_action_plan(
        AnalyzeRequest(situation="suspicious"),
        ExternalLookup(),
    )

    assert [action.action_id for action in actions] == [
        "general_safe_verification"
    ]
    assert actions[0].steps
    assert actions[0].contacts == []
    assert actions[0].contact is None
