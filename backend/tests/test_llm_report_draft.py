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
    assert "500,000원" in result.sections.damage_details
    assert "110-123-456789" in result.sections.incident_narrative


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

    assert "유형: 계좌이체 및 송금" in result.sections.damage_details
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

    assert "유형: 계좌이체 및 송금" in result.sections.damage_details
    assert "전달·노출 정보: 이름·연락처·주소 전달" in result.sections.damage_details
    assert "피해 금액: 140,000원" in result.sections.damage_details
    assert "신고 이유" not in result.model_dump_json(ensure_ascii=False)


def test_report_draft_combines_repeated_labels_from_multi_select_answers(monkeypatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    request = DamageReportDraftRequest(
        answers={
            "exposed_info": ["contact_basic", "card_details", "account_number"],
        },
    )

    result = LunaReportDraftGenerator().generate(request)

    assert result.sections.damage_details.count("전달·노출 정보:") == 1
    assert "이름·연락처·주소 전달 · 카드번호·CVC 전달 · 계좌번호 전달" in result.sections.damage_details
