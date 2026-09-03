import json

from app.services.bank_inference import infer_bank_candidates


class FakeResponse:
    def __init__(self, payload: dict) -> None:
        self._payload = payload

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict:
        return self._payload


class FakeClient:
    def __init__(self, response: FakeResponse) -> None:
        self.response = response
        self.calls: list[dict] = []

    def post(self, url: str, **kwargs: object) -> FakeResponse:
        self.calls.append(kwargs)
        return self.response


def test_account_format_fallback_returns_low_confidence_review_candidates() -> None:
    candidates = infer_bank_candidates("3120196343921")

    assert [item.bank for item in candidates] == ["NH농협은행", "신한은행", "우리은행"]
    assert all(item.source == "account_format" for item in candidates)
    assert candidates[0].confidence < 0.5


def test_openai_bank_inference_sends_only_a_masked_format_signature(monkeypatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    client = FakeClient(FakeResponse({
        "output_text": json.dumps({
            "candidates": [{
                "bank": "NH농협은행",
                "confidence": 0.61,
                "reason": "앞자리와 구분 형식이 유사합니다.",
            }],
        }, ensure_ascii=False),
    }))

    candidates = infer_bank_candidates("3120196343921", client=client)

    assert candidates[0].source == "openai"
    request_text = client.calls[0]["json"]["input"][1]["content"]
    assert "3120196343921" not in request_text
    assert '"digit_count": 13' in request_text
