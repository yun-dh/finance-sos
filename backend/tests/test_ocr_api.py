import io
import json

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import main
from app.services import analysis as analysis_module
from app.services.ocr import (
    extract_phone_candidates,
    extract_url_candidates,
    mask_sensitive_data,
)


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


def test_extract_phone_candidates_normalizes_and_deduplicates_ocr_values() -> None:
    candidates = extract_phone_candidates(
        "통화 070 4499 2858, 02-2269-2808, 다시 070-4499-2858, 시간 17:13"
    )

    assert candidates == ["070-4499-2858", "02-2269-2808"]


def test_extract_url_candidates_normalizes_and_deduplicates_ocr_values() -> None:
    candidates = extract_url_candidates(
        "배송 조회 https://EXAMPLE.com/path?no=1, 다시 example.com/path?no=1 "
        "보조 www.safe.example/check). 이메일 user@example.com 파일 evidence.png"
    )

    assert candidates == [
        "https://example.com/path?no=1",
        "https://www.safe.example/check",
    ]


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
            "110-123-456789로 송금하세요. https://danger.example/login"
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
    assert body["phone_candidates"] == [
        "010-1234-5678",
        "070-4499-2858",
        "02-2269-2808",
    ]
    assert body["documents"][0]["phone_candidates"] == body["phone_candidates"]
    assert body["url_candidates"] == ["https://danger.example/login"]
    assert body["documents"][0]["url_candidates"] == body["url_candidates"]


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
    # A message saying "transfer complete" can itself be the scam lure. OCR
    # contributes a signal, but only an explicit user answer confirms loss.
    assert body["risk_level"] == "caution"
    assert body["ocr_text"] == "이체 완료. 안전계좌로 송금하고 앱을 설치하세요."
    assert any("OCR" in signal["title"] for signal in body["signals"])


def test_analyze_with_attachments_returns_phone_candidates_but_keeps_ocr_masked(
    monkeypatch,
) -> None:
    monkeypatch.setattr(
        main,
        "ocr_service",
        FakeOCRService("070-4499-2858과 02 2269 2808에서 전화가 왔습니다."),
    )
    payload = {
        "situation": "victimized",
        "channels": ["phone"],
        "answers": {},
        "additional_info": {},
    }

    response = client.post(
        "/api/analyze-with-attachments",
        data={"payload": json.dumps(payload)},
        files=[("files", ("calls.png", png_bytes(), "image/png"))],
    )

    assert response.status_code == 200
    body = response.json()
    assert body["ocr_phone_candidates"] == ["070-4499-2858", "02-2269-2808"]
    assert "070-4499-2858" not in body["ocr_text"]
    assert "02-2269-2808" not in body["ocr_text"]
    assert body["ocr_text"].count("[전화번호]") == 2


@pytest.mark.parametrize("situation", ["suspicious", "victimized"])
def test_attachment_passes_ocr_identifiers_to_external_checks(
    monkeypatch,
    situation: str,
) -> None:
    captured: dict[str, object] = {}

    class FakeExternalCheckClient:
        def check(
            self,
            additional_info: dict[str, str],
            *,
            ocr_urls: list[str],
            ocr_phones: list[str],
        ) -> list[object]:
            captured.update(
                additional_info=additional_info,
                ocr_urls=ocr_urls,
                ocr_phones=ocr_phones,
            )
            return []

    monkeypatch.setattr(
        main,
        "ocr_service",
        FakeOCRService(
            "배송 조회 scam.example/claim, 문의 070-4499-2858"
        ),
    )
    monkeypatch.setattr(
        analysis_module,
        "external_check_client",
        FakeExternalCheckClient(),
    )
    payload = {
        "situation": situation,
        "channels": ["message"],
        "answers": {},
        "additional_info": {},
    }

    response = client.post(
        "/api/analyze-with-attachments",
        data={"payload": json.dumps(payload)},
        files=[("files", ("message.png", png_bytes(), "image/png"))],
    )

    assert response.status_code == 200
    assert captured["ocr_urls"] == ["https://scam.example/claim"]
    assert captured["ocr_phones"] == ["070-4499-2858"]
    assert response.json()["ocr_url_candidates"] == ["https://scam.example/claim"]
    assert response.json()["ocr_phone_candidates"] == ["070-4499-2858"]


def test_ocr_endpoint_rejects_non_image_upload(monkeypatch) -> None:
    monkeypatch.setattr(main, "ocr_service", FakeOCRService("사용되지 않음"))

    response = client.post(
        "/api/ocr",
        files=[("files", ("note.txt", b"not an image", "text/plain"))],
    )

    assert response.status_code == 415
