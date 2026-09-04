import json
import httpx
import pytest
from app.services.ocr_refinement import LunaOCRRefiner


def service_with_response(monkeypatch, text, status=200):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    def handler(request):
        payload = json.loads(request.content)
        assert payload["model"] == "gpt-5.6-luna"
        assert payload["store"] is False
        assert "010-1234-5678" not in json.dumps(payload)
        return httpx.Response(status, json={"output_text": json.dumps({"text": text, "outline": "- 송금 금액: 50,000원"})})
    return LunaOCRRefiner(client=httpx.Client(transport=httpx.MockTransport(handler)))


def test_refines_masked_ocr_without_changing_facts(monkeypatch):
    service = service_with_response(monkeypatch, "송금 요청\n금액 50,000원\n연락처 [전화번호]")
    result = service.refine("송금 요청 금액 50,000원 연락처 010-1234-5678")
    assert result.status == "refined"
    assert result.text == "송금 요청\n금액 50,000원\n연락처 [전화번호]"
    assert result.outline == "- 송금 금액: 50,000원"


def test_missing_key_returns_original_with_explicit_status(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    result = LunaOCRRefiner().refine("송금 요청")
    assert result.status == "missing_key"
    assert result.text == "송금 요청"
    assert result.outline == "- 송금 요청"


@pytest.mark.parametrize("changed", [
    "금액 500,000원", "금액 50,000원 송금완료 1건", "",
    "금액 50,000원 https://changed.example",
])
def test_changed_numbers_or_links_reject_model_output(monkeypatch, changed):
    original = "금액 50,000원 https://original.example"
    result = service_with_response(monkeypatch, changed).refine(original)
    assert result.status == "invalid_response"
    assert result.text == original


def test_api_failure_preserves_original(monkeypatch):
    result = service_with_response(monkeypatch, "unused", 401).refine("송금 요청")
    assert result.status == "authentication_error"
    assert result.text == "송금 요청"


def test_empty_ocr_does_not_call_api(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    def fail(request):
        pytest.fail("empty OCR must not call API")
    result = LunaOCRRefiner(client=httpx.Client(transport=httpx.MockTransport(fail))).refine("  ")
    assert result.status == "empty"
