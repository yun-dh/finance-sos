import io
import json

from fastapi.testclient import TestClient
from PIL import Image

from app import main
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


def test_mask_sensitive_data_preserves_iso_incident_date() -> None:
    result = mask_sensitive_data("피해 발생일은 2026-08-09입니다.")

    assert "2026-08-09" in result
    assert "[계좌번호]" not in result


def test_mask_sensitive_data_replaces_account_without_separators() -> None:
    result = mask_sensitive_data("상대 계좌는 110123456789입니다.")

    assert "110123456789" not in result
    assert "[계좌번호]" in result


def test_ocr_endpoint_returns_masked_text_for_image_upload(monkeypatch) -> None:
    monkeypatch.setattr(
        main,
        "ocr_service",
        FakeOCRService("010-1234-5678로 연락하고 110-123-456789로 송금하세요."),
    )

    response = client.post(
        "/api/ocr",
        files=[("files", ("message.png", png_bytes(), "image/png"))],
    )

    assert response.status_code == 200
    body = response.json()
    assert body["documents"][0]["filename"] == "message.png"
    assert "010-1234-5678" not in body["combined_text"]
    assert "110-123-456789" not in body["combined_text"]
    assert "[전화번호]" in body["combined_text"]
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
    assert body["risk_level"] == "urgent"
    assert body["ocr_text"] == "이체 완료. 안전계좌로 송금하고 앱을 설치하세요."
    assert any("OCR" in signal["title"] for signal in body["signals"])


def test_ocr_endpoint_rejects_non_image_upload(monkeypatch) -> None:
    monkeypatch.setattr(main, "ocr_service", FakeOCRService("사용되지 않음"))

    response = client.post(
        "/api/ocr",
        files=[("files", ("note.txt", b"not an image", "text/plain"))],
    )

    assert response.status_code == 415
