import io
import json

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import main
from app.schemas import ExternalLookup
from app.services import analysis as analysis_service
from app.services.ocr import mask_sensitive_data


client = TestClient(main.app)


def png_bytes() -> bytes:
    image = Image.new("RGB", (8, 8), color="white")
    output = io.BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


class FakeOCRService:
    def __init__(self, text: str) -> None:
        self.text = text

    def extract_text(self, image_bytes: bytes) -> str:
        assert image_bytes.startswith(b"\x89PNG")
        return self.text


def test_mask_sensitive_data_replaces_phone_and_account_number() -> None:
    result = mask_sensitive_data(
        "연락처 010-1234-5678, 계좌 110-123-456789로 보내라고 했어요."
    )

    assert "010-1234-5678" not in result
    assert "110-123-456789" not in result
    assert "[전화번호]" in result
    assert "[계좌번호]" in result


@pytest.mark.parametrize(
    "phone_number",
    [
        "010-1234-5678",
        "070-4499-2858",
        "02-2269-2808",
        "031-234-5678",
        "051 1234 5678",
        "0507-1234-5678",
        "080-123-4567",
        "01012345678",
        "07044992858",
        "0222692808",
    ],
)
def test_mask_sensitive_data_replaces_supported_domestic_phone_formats(
    phone_number: str,
) -> None:
    result = mask_sensitive_data(f"연락처 {phone_number} 확인")

    assert phone_number not in result
    assert result.count("[전화번호]") == 1


def test_mask_sensitive_data_preserves_non_phone_numbers() -> None:
    text = (
        "날짜 2026-08-13, 시간 17:13, 금액 500,000원, "
        "공식 연락처 112 118 1332 1394"
    )

    assert mask_sensitive_data(text) == text


def test_mask_sensitive_data_keeps_identifier_replacement_order() -> None:
    result = mask_sensitive_data(
        "주민등록번호 900101-1234567, 카드 1234-5678-9012-3456, "
        "계좌 110-123-456789"
    )

    assert result.count("[주민등록번호]") == 1
    assert result.count("[카드번호]") == 1
    assert result.count("[계좌번호]") == 1
    assert "[전화번호]" not in result


def test_ocr_endpoint_returns_masked_text_for_image_upload(monkeypatch) -> None:
    monkeypatch.setattr(
        main,
        "ocr_service",
        FakeOCRService(
            "010-1234-5678, 070-4499-2858, 02-2269-2808로 연락하고 "
            "110-123-456789로 송금하세요."
        ),
    )

    response = client.post(
        "/api/ocr",
        files=[("files", ("message.png", png_bytes(), "image/png"))],
    )

    assert response.status_code == 200
    body = response.json()
    assert body["documents"][0]["filename"] == "message.png"
    assert "010-1234-5678" not in body["combined_text"]
    assert "070-4499-2858" not in body["combined_text"]
    assert "02-2269-2808" not in body["combined_text"]
    assert "110-123-456789" not in body["combined_text"]
    assert body["combined_text"].count("[전화번호]") == 3
    assert "[계좌번호]" in body["combined_text"]


def test_analyze_with_attachments_uses_ocr_text_for_risk_signals(monkeypatch) -> None:
    monkeypatch.setattr(
        main,
        "ocr_service",
        FakeOCRService("이체 완료. 안전계좌로 송금하고 앱을 설치하세요."),
    )

    payload = {
        "situation": "victimized",
        "channels": ["message"],
        "answers": {},
        "additional_info": {},
        "has_attachment": True,
        "attachment_count": 1,
    }
    response = client.post(
        "/api/analyze-with-attachments",
        data={"payload": json.dumps(payload)},
        files=[("files", ("message.png", png_bytes(), "image/png"))],
    )

    assert response.status_code == 200
    body = response.json()
    assert body["risk_level"] == "caution"
    assert body["ocr_text"] == "이체 완료. 안전계좌로 송금하고 앱을 설치하세요."
    assert any(
        signal["title"] == "OCR에서 이체·결제 완료 표현을 확인했어요"
        for signal in body["signals"]
    )
    assert all(
        signal["title"] != "금전 피해가 발생했어요"
        for signal in body["signals"]
    )


def test_analyze_with_attachments_uses_raw_ocr_for_external_lookup(monkeypatch) -> None:
    monkeypatch.setattr(main, "ocr_service", FakeOCRService("발신번호 070-7739-1535"))
    captured: dict[str, str] = {}

    def fake_lookup(request, *, raw_ocr_text: str = "", client=None):
        captured["raw_ocr_text"] = raw_ocr_text
        return ExternalLookup(consented=True)

    monkeypatch.setattr(analysis_service, "lookup_external_targets", fake_lookup)
    payload = {
        "situation": "suspicious",
        "channels": ["phone"],
        "answers": {},
        "additional_info": {},
        "has_attachment": True,
        "attachment_count": 1,
        "external_lookup_consent": True,
    }

    response = client.post(
        "/api/analyze-with-attachments",
        data={"payload": json.dumps(payload)},
        files=[("files", ("message.png", png_bytes(), "image/png"))],
    )

    assert response.status_code == 200
    assert captured["raw_ocr_text"] == "발신번호 070-7739-1535"
    assert "070-7739-1535" not in response.json()["ocr_text"]
    assert response.json()["display_ocr_text"] == "발신번호 070-7739-1535"


def test_ocr_endpoint_rejects_non_image_upload(monkeypatch) -> None:
    monkeypatch.setattr(main, "ocr_service", FakeOCRService("사용되지 않음"))

    response = client.post(
        "/api/ocr",
        files=[("files", ("note.txt", b"not an image", "text/plain"))],
    )

    assert response.status_code == 415


def test_ocr_review_returns_cleaned_and_original_text(monkeypatch):
    from app.services.ocr_refinement import OCRRefinement
    monkeypatch.setattr(main, "ocr_service", FakeOCRService("송금 요청 50,000원"))
    class Refiner:
        def refine(self, text):
            assert text == "송금 요청 50,000원"
            return OCRRefinement("송금 요청\n50,000원", "refined", "정리 완료")
    monkeypatch.setattr(main, "ocr_refiner", Refiner())
    response = client.post("/api/ocr", data={"refine": "true"},
        files=[("files", ("message.png", png_bytes(), "image/png"))])
    assert response.status_code == 200
    assert response.json()["review_text"] == "송금 요청\n50,000원"
    assert response.json()["combined_text"] == "송금 요청 50,000원"
    assert response.json()["refinement_status"] == "refined"


def test_reviewed_text_is_used_and_masked_for_analysis(monkeypatch):
    captured = {}
    real = main.analyze_case
    def capture(request, *, raw_ocr_text=""):
        captured["text"] = request.ocr_text
        captured["raw"] = raw_ocr_text
        return real(request, raw_ocr_text=raw_ocr_text)
    monkeypatch.setattr(main, "analyze_case", capture)
    response = client.post("/api/analyze", json={"situation": "suspicious",
        "ocr_text": "송금하지 않았음. 연락처 010-1234-5678", "has_attachment": True})
    assert response.status_code == 200
    assert captured["text"] == "송금하지 않았음. 연락처 [전화번호]"
    assert captured["raw"] == "송금하지 않았음. 연락처 010-1234-5678"
    assert "010-1234-5678" not in response.json()["ocr_text"]


def test_review_restores_local_identifiers_after_masked_luna_request(monkeypatch):
    import httpx
    from app.services.ocr_refinement import LunaOCRRefiner
    original = "연락처 010-1234-5678, 다른 번호 070-1234-5678, 계좌 110-123-456789. 날짜 2026-09-03"
    monkeypatch.setattr(main, "ocr_service", FakeOCRService(original))
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    def handler(request):
        payload = json.loads(request.content)
        masked = payload["input"][1]["content"]
        assert "010-1234-5678" not in masked
        assert "070-1234-5678" not in masked
        assert "110-123-456789" not in masked
        assert "2026-09-03" in masked
        return httpx.Response(200, json={"output_text": json.dumps({"text": masked.replace(", ", ",\\n")})})
    monkeypatch.setattr(main, "ocr_refiner", LunaOCRRefiner(client=httpx.Client(transport=httpx.MockTransport(handler))))
    response = client.post("/api/ocr", data={"refine": "true"},
        files=[("files", ("message.png", png_bytes(), "image/png"))])
    assert response.status_code == 200
    body = response.json()
    assert body["refinement_status"] == "refined"
    assert body["review_text"] == original.replace(", ", ",\\n")
    assert body["combined_text"] == original
    assert "010-1234-5678" not in body["documents"][0]["text"]


def test_review_missing_key_preserves_editable_phone(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setattr(main, "ocr_service", FakeOCRService("전화 010-1234-5678"))
    response = client.post("/api/ocr", data={"refine": "true"},
        files=[("files", ("message.png", png_bytes(), "image/png"))])
    assert response.json()["review_text"] == "전화 010-1234-5678"
    assert response.json()["refinement_status"] == "missing_key"
