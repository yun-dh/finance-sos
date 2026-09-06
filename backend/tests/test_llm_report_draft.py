import json

import httpx

from app.schemas import DamageReportDraftRequest, DamageReportFacts
from app.services.llm_report_draft import LunaReportDraftGenerator, build_fact_atoms


def test_fallback_uses_only_explicit_answers_and_selected_facts(monkeypatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    request = DamageReportDraftRequest(
        channels=["social_trade"],
        answers={
            "financial_loss": "transfer",
            "trade_status": ["delivery_missing", "seller_disappeared"],
        },
        facts=DamageReportFacts(
            amount="500,000원",
            bank="신한은행",
            account="110-123-456789",
            counterparty_identity="김철수",
        ),
    )

    result = LunaReportDraftGenerator().generate(request)

    assert result.generation_mode == "fallback"
    assert "500,000원" in result.sections.damage_details
    assert "110-123-456789" in result.sections.incident_narrative
    assert "상품을 받지 못" in result.sections.damage_details
    assert "연락이 끊" in result.sections.current_situation
    assert "검찰" not in result.sections.incident_narrative


def test_openai_receives_placeholders_instead_of_sensitive_values(monkeypatch) -> None:
    captured: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured.update(json.loads(request.content))
        return httpx.Response(200, json={
            "output": [{
                "type": "message",
                "content": [{"type": "output_text", "text": '{"sections":{"damage_details":["F1"],"incident_narrative":["F2"],"current_situation":[],"report_reason":[]}}'}],
            }],
        })

    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    request = DamageReportDraftRequest(
        facts=DamageReportFacts(
            amount="500,000원",
            account="110-123-456789",
            counterparty_identity="김철수",
        )
    )
    service = LunaReportDraftGenerator(client=httpx.Client(transport=httpx.MockTransport(handler)))

    result = service.generate(request)
    serialized_request = json.dumps(captured, ensure_ascii=False)

    assert result.generation_mode == "ai"
    assert "500,000원" not in serialized_request
    assert "110-123-456789" not in serialized_request
    assert "김철수" not in serialized_request
    assert "<피해금액>" in serialized_request
    assert "<계좌번호>" in serialized_request
    assert "피해·노출 내용" in serialized_request
    assert "발생·진행 경위" in serialized_request
    assert "현재 상황·필요한 조치" in serialized_request
    assert "사실을 추론하지 말 것" in serialized_request
    assert "500,000원" in result.sections.damage_details
    assert "110-123-456789" not in result.sections.incident_narrative


def test_invalid_model_ids_cannot_create_new_report_facts(monkeypatch) -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={
            "output": [{
                "type": "message",
                "content": [{"type": "output_text", "text": '{"sections":{"damage_details":["INVENTED"],"incident_narrative":["INVENTED"],"current_situation":["INVENTED"],"report_reason":["INVENTED"]}}'}],
            }],
        })

    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    request = DamageReportDraftRequest(answers={"financial_loss": "transfer"})
    service = LunaReportDraftGenerator(client=httpx.Client(transport=httpx.MockTransport(handler)))

    result = service.generate(request)

    assert "계좌이체 또는 송금이 이루어졌습니다." in result.sections.damage_details
    assert "INVENTED" not in json.dumps(result.model_dump(), ensure_ascii=False)


def test_fact_atom_prompt_masks_sensitive_free_text() -> None:
    atoms = build_fact_atoms(
        DamageReportDraftRequest(
            answer_notes={"financial_loss": "010-1234-5678과 통화 후 송금했습니다."}
        )
    )

    prompt = " ".join(atom.prompt_text for atom in atoms)
    output = " ".join(atom.output_text for atom in atoms)
    assert "010-1234-5678" not in prompt
    assert "[전화번호]" in prompt
    assert "010-1234-5678" in output


def test_datetime_local_value_is_rendered_as_readable_korean() -> None:
    atoms = build_fact_atoms(
        DamageReportDraftRequest(
            facts=DamageReportFacts(occurred_at="2026-08-13T17:13")
        )
    )

    output = " ".join(atom.output_text for atom in atoms)
    assert "2026년 8월 13일 17시 13분" in output
    assert "2026-08-13T17:13" not in output


def test_report_draft_renders_selected_facts_as_compact_outline(monkeypatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    request = DamageReportDraftRequest(
        answers={
            "financial_loss": "transfer",
            "exposed_info": "contact_basic",
        },
        facts=DamageReportFacts(amount="140,000원"),
    )

    result = LunaReportDraftGenerator().generate(request)

    assert "계좌이체 또는 송금이 이루어졌습니다." in result.sections.damage_details
    assert "이름·연락처·주소를 전달했습니다." in result.sections.damage_details
    assert "피해 금액은 140,000원입니다." in result.sections.damage_details
    assert "신고 이유" not in result.model_dump_json(ensure_ascii=False)


def test_report_draft_turns_status_labels_into_natural_korean_sentences(monkeypatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    result = LunaReportDraftGenerator().generate(DamageReportDraftRequest(
        answers={
            "financial_loss": "none",
            "exposed_info": "contact_basic",
        },
    ))

    assert "금전 피해 유형은 금전 피해 없음입니다" not in result.sections.damage_details
    assert "현재까지 금전 피해는 확인되지 않았습니다." in result.sections.damage_details
    assert "이름·연락처·주소를 전달했습니다." in result.sections.damage_details


def test_short_free_form_note_is_rendered_as_a_sentence(monkeypatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    result = LunaReportDraftGenerator().generate(DamageReportDraftRequest(
        additional_info={"description": "카드발급."},
    ))

    assert "사용자는 카드 발급과 관련된 내용을 설명했습니다." in result.sections.damage_details
    assert "카드발급." not in result.sections.damage_details


def test_current_situation_separates_summary_from_recommended_actions(monkeypatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    result = LunaReportDraftGenerator().generate(DamageReportDraftRequest(
        analysis_summary="사용자는 전화로 연락을 받았습니다.",
        recommended_actions=["상대방이 아닌 공식 대표번호로 직접 확인하세요."],
    ))

    assert "현재 상황 요약: 사용자는 전화로 연락을 받았습니다.\n\n필요한 조치:" in result.sections.current_situation


def test_ai_selection_does_not_append_unselected_fallback_facts(monkeypatch) -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={
            "output": [{
                "type": "message",
                "content": [{
                    "type": "output_text",
                    "text": '{"sections":{"damage_details":["F1"],"incident_narrative":[],"current_situation":[]}}',
                }],
            }],
        })

    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    result = LunaReportDraftGenerator(client=httpx.Client(transport=httpx.MockTransport(handler))).generate(
        DamageReportDraftRequest(
            answers={"financial_loss": "none", "exposed_info": "contact_basic"},
        )
    )

    assert result.sections.damage_details == "현재까지 금전 피해는 확인되지 않았습니다."
