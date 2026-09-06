import json
import httpx
import pytest
from app.services.ocr_refinement import LunaOCRRefiner, build_structured_review


def service_with_response(monkeypatch, text, status=200):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    def handler(request):
        payload = json.loads(request.content)
        assert payload["model"] == "gpt-5.6-luna"
        assert payload["store"] is False
        assert "010-1234-5678" not in json.dumps(payload)
        return httpx.Response(status, json={"output_text": json.dumps({
            "summary": "OCR 내용을 정리했어요.",
            "facts": [],
            "sections": [{"title": "내용 정리", "text": text}],
            "needs_review": [],
        })})
    return LunaOCRRefiner(client=httpx.Client(transport=httpx.MockTransport(handler)))


def test_refines_masked_ocr_without_changing_facts(monkeypatch):
    service = service_with_response(monkeypatch, "송금 요청\n금액 50,000원\n연락처 [전화번호]")
    result = service.refine("송금 요청 금액 50,000원 연락처 010-1234-5678")
    assert result.status == "refined"
    assert result.text == "송금 요청\n금액 50,000원\n연락처 [전화번호]"
    assert result.structured_review is not None
    assert result.structured_review.sections[0].title == "내용 정리"


def test_missing_key_returns_original_with_explicit_status(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    result = LunaOCRRefiner().refine("송금 요청")
    assert result.status == "missing_key"
    assert result.text == "송금 요청"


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


def test_phone_history_fallback_keeps_call_details_and_drops_screen_chrome():
    review = build_structured_review(
        """l
62
편집
대한민국
010-1234-5678
통화 기록
착신 통화
오늘·오후 3:37
41초
이름 추가
전화번호
최근 항목
즐겨찾기
최근 통화
연락처
키패드
음성 사서함
동생"""
    )

    assert review.sections[0].text == """010-1234-5678
착신 통화
오늘·오후 3:37
41초
동생"""
    assert review.facts[0].value == "010-1234-5678"
