import json
from pathlib import Path

import httpx
from fastapi.testclient import TestClient

from app.main import app
from app.services.ecrm_answers import CATALOG, EcrmAnswerRequest, generate_ecrm_answers, validate_answers


def test_only_verified_romance_questions_are_available():
    assert len(CATALOG["types"]["로맨스스캠"]) == 19
    assert generate_ecrm_answers(EcrmAnswerRequest(detail_type="직거래사기"))["status"] == "unverified"


def test_frontend_question_snapshot_matches_backend():
    path = Path(__file__).resolve().parents[2] / "frontend/lib/ecrm-content-questions.json"
    assert json.loads(path.read_text()) == CATALOG


def test_ai_cannot_fill_consent_or_invent_facts():
    questions = CATALOG["types"]["로맨스스캠"]
    facts = {"F1": {"text": "송금", "output": "10만 원을 송금했다."}}
    result = validate_answers({"answers": {"romance_10": ["F1", "FAKE", "F1"], "romance_15": ["F1"], "unknown": ["F1"]}}, questions, facts)
    assert result == {"romance_10": {"text": "10만 원을 송금했다.", "evidence_ids": ["F1"]}}
    assert validate_answers({"answers": []}, questions, facts) == {}


def test_no_api_key_does_not_invent_fallback_answers(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    result = generate_ecrm_answers(EcrmAnswerRequest(detail_type="로맨스스캠", ocr_text="수술비를 보내 주세요."))
    assert result["status"] == "unavailable"
    assert result["answers"] == {}


def test_api_selection_is_bound_to_masked_evidence(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test")
    def respond(request):
        payload = json.loads(request.content)
        assert "01012345678" not in request.content.decode()
        assert payload["store"] is False
        supplied = json.loads(payload["input"][1]["content"])
        assert "romance_18" not in [q["id"] for q in supplied["questions"]]
        return httpx.Response(200, json={"output": [{"type": "message", "content": [{"type": "output_text", "text": json.dumps({"answers": {"romance_13": ["O0"], "romance_18": ["O0"]}})}]}]})
    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        result = generate_ecrm_answers(EcrmAnswerRequest(detail_type="로맨스스캠", ocr_text="전화번호 01012345678"), client)
    assert result["status"] == "ai"
    assert result["answers"]["romance_13"]["text"] == "전화번호 01012345678"
    assert "romance_18" not in result["answers"]


def test_endpoint_unknown_type_does_not_call_external_service():
    response = TestClient(app).post("/api/ecrm-answers", json={"detail_type": "직거래사기"})
    assert response.status_code == 200
    assert response.json()["answers"] == {}
