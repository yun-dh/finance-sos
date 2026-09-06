import io
import json
import os

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import main
from app.schemas import ExternalLookup
from app.services import analysis as analysis_service
from app.services.ocr import _configure_ocr_cache, mask_sensitive_data
from app.services.ocr import OCRService


client = TestClient(main.app)


def png_bytes() -> bytes:
    image = Image.new("RGB", (8, 8), color="white")
    output = io.BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


def test_ocr_cache_uses_configured_persistent_directory(monkeypatch, tmp_path) -> None:
    cache_dir = tmp_path / "ocr-cache"
    monkeypatch.delenv("PADDLE_PDX_CACHE_HOME", raising=False)
    monkeypatch.setenv("FINANCE_SOS_OCR_CACHE_DIR", str(cache_dir))

    configured = _configure_ocr_cache()

    assert configured == cache_dir
    assert cache_dir.is_dir()
    assert os.environ["PADDLE_PDX_CACHE_HOME"] == str(cache_dir)
    assert os.environ["MPLCONFIGDIR"] == str(cache_dir.parent / "finance-sos-matplotlib")


def test_ocr_cache_removes_empty_model_directories(monkeypatch, tmp_path) -> None:
    cache_dir = tmp_path / "ocr-cache"
    models_dir = cache_dir / "official_models"
    empty_detection_dir = models_dir / "PP-OCRv5_mobile_det_onnx"
    empty_detection_dir.joinpath(".cache").mkdir(parents=True)
    valid_recognition_dir = models_dir / "korean_PP-OCRv5_mobile_rec_onnx"
    valid_recognition_dir.mkdir(parents=True)
    valid_recognition_dir.joinpath("inference.onnx").write_bytes(b"model")
    monkeypatch.delenv("PADDLE_PDX_CACHE_HOME", raising=False)
    monkeypatch.setenv("FINANCE_SOS_OCR_CACHE_DIR", str(cache_dir))

    _configure_ocr_cache()

    assert not empty_detection_dir.exists()
    assert valid_recognition_dir.exists()


def test_ocr_service_prepare_loads_pipeline_before_first_image(monkeypatch) -> None:
    calls: list[str] = []

    class Pipeline:
        _finance_sos_numpy = None

    def factory():
        calls.append("created")
        return Pipeline()

    service = OCRService(pipeline_factory=factory)
    service.prepare()
    service.prepare()

    assert calls == ["created"]


def test_ocr_service_can_use_openai_vision_without_loading_local_model(monkeypatch) -> None:
    monkeypatch.setenv("OCR_PROVIDER", "openai")
    calls: list[str] = []

    service = OCRService(
        pipeline_factory=lambda: calls.append("local") or object(),
        vision_extractor=lambda image_bytes, mime_type: f"vision:{len(image_bytes)}:{mime_type}",
    )

    assert service.extract_text(png_bytes()) == f"vision:{len(png_bytes())}:image/png"
    assert calls == []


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
    import re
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
        markers = re.findall(r"\[OCR_PRIVATE_[^\]]+\]", masked)
        return httpx.Response(200, json={"output_text": json.dumps({
            "summary": "송금 요청과 연락처가 확인됐어요.",
            "facts": [
                {"kind": "phone", "label": "전화번호", "value": markers[0]},
                {"kind": "phone", "label": "전화번호", "value": markers[1]},
                {"kind": "account", "label": "계좌번호", "value": markers[2]},
                {"kind": "date", "label": "날짜", "value": "2026-09-03"},
            ],
            "sections": [{"title": "내용 정리", "text": masked.replace(", ", ",\\n")}],
            "needs_review": [],
        })})
    monkeypatch.setattr(main, "ocr_refiner", LunaOCRRefiner(client=httpx.Client(transport=httpx.MockTransport(handler))))
    response = client.post("/api/ocr", data={"refine": "true"},
        files=[("files", ("message.png", png_bytes(), "image/png"))])
    assert response.status_code == 200
    body = response.json()
    assert body["refinement_status"] == "refined"
    assert body["review_text"] == original.replace(", ", ",\\n")
    assert body["structured_review"]["summary"] == "송금 요청과 연락처가 확인됐어요."
    assert [fact["value"] for fact in body["structured_review"]["facts"]] == [
        "010-1234-5678", "070-1234-5678", "110-123-456789", "2026-09-03",
    ]
    assert body["combined_text"] == original
    assert "010-1234-5678" not in body["documents"][0]["text"]


def test_review_missing_key_preserves_editable_phone(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setattr(main, "ocr_service", FakeOCRService("전화 010-1234-5678"))
    response = client.post("/api/ocr", data={"refine": "true"},
        files=[("files", ("message.png", png_bytes(), "image/png"))])
    assert response.json()["review_text"] == "전화 010-1234-5678"
    assert response.json()["refinement_status"] == "missing_key"


def test_structured_review_removes_navigation_chrome_and_keeps_split_identifiers() -> None:
    """A formatter that leaks app chrome or drops a split identifier makes review unsafe."""
    from app.services.ocr_refinement import build_structured_review

    review = build_structured_review(
        "홈\n메뉴\n판매자 김철수\n전화 010-\n1234-\n5678\n"
        "국민은행 123-\n456-\n789012\n입금 금액 50,000원\n"
        "상품은 발송하지 않았습니다.\n확인"
    )

    assert review.sections[0].text == (
        "판매자 김철수\n전화 010-1234-5678\n국민은행 123-456-789012\n"
        "입금 금액 50,000원\n상품은 발송하지 않았습니다."
    )
    assert [(fact.kind, fact.value) for fact in review.facts] == [
        ("phone", "010-1234-5678"),
        ("account", "123-456-789012"),
        ("amount", "50,000원"),
    ]
    assert review.discarded_count == 3


def test_structured_review_joins_an_explicitly_continued_url() -> None:
    """A split URL must remain one selectable value when its continuation is unambiguous."""
    from app.services.ocr_refinement import build_structured_review

    review = build_structured_review("송금 링크\nhttps://example.com/\npayment?order=123\n확인")

    assert [(fact.kind, fact.value) for fact in review.facts] == [
        ("url", "https://example.com/payment?order=123"),
    ]
    assert review.sections[0].text == "송금 링크\nhttps://example.com/payment?order=123"


def test_ocr_endpoint_returns_transfer_candidate_without_auto_deciding(monkeypatch) -> None:
    monkeypatch.setattr(
        main,
        "ocr_service",
        FakeOCRService(
            "송금 완료\n받는 분 김철수\n신한은행 110-123-456789\n"
            "이체 금액 500,000원\n이체 일시 2026.08.13 17:13"
        ),
    )

    response = client.post(
        "/api/ocr",
        files=[("files", ("transfer.png", png_bytes(), "image/png"))],
    )

    assert response.status_code == 200
    candidate = response.json()["transfer_candidates"][0]
    assert candidate["counterparty"] == "김철수"
    assert candidate["bank"] == "신한은행"
    assert candidate["account"] == "110-123-456789"
    assert candidate["amount"] == "500,000원"


def test_ocr_endpoint_keeps_successful_images_when_one_file_is_invalid(monkeypatch) -> None:
    monkeypatch.setattr(main, "ocr_service", FakeOCRService("이체 완료\n이체금액 10,000원\n일시 2026.08.13 17:13"))

    response = client.post(
        "/api/ocr",
        files=[
            ("files", ("transfer.png", png_bytes(), "image/png")),
            ("files", ("note.txt", b"not an image", "text/plain")),
        ],
    )

    assert response.status_code == 200
    assert [document["status"] for document in response.json()["documents"]] == ["success", "error"]
    assert "이체 완료" in response.json()["combined_text"]


def test_analyze_with_unreadable_attachment_keeps_manual_report_fallback(monkeypatch) -> None:
    payload = {
        "situation": "victimized",
        "channels": ["message"],
        "answers": {"financial_loss": "transfer"},
        "additional_info": {},
        "has_attachment": True,
        "attachment_count": 1,
    }

    response = client.post(
        "/api/analyze-with-attachments",
        data={"payload": json.dumps(payload)},
        files=[("files", ("broken.png", b"not an image", "image/png"))],
    )

    assert response.status_code == 200
    assert response.json()["risk_level"] == "urgent"
    assert response.json()["ocr_documents"][0]["status"] == "error"
    assert response.json()["transfer_candidates"] == []


def test_naver_confirmed_brand_is_removed_but_uncertain_business_remains(monkeypatch) -> None:
    class Verification:
        def __init__(self, status: str) -> None:
            self.status = status

    monkeypatch.setattr(
        main,
        "ocr_service",
        FakeOCRService(
            "이체 완료\n예금주 스타벅스\n계좌번호 110-123-456789\n이체금액 30,000원"
        ),
    )
    monkeypatch.setattr(
        main,
        "verify_business_name_with_naver",
        lambda _name: Verification("confirmed_official"),
    )
    payload = {
        "situation": "victimized",
        "channels": ["social_trade"],
        "answers": {},
        "additional_info": {},
        "external_lookup_consent": True,
    }

    confirmed_response = client.post(
        "/api/analyze-with-attachments",
        data={"payload": json.dumps(payload)},
        files=[("files", ("brand.png", png_bytes(), "image/png"))],
    )
    assert confirmed_response.json()["transfer_candidates"] == []

    monkeypatch.setattr(
        main,
        "verify_business_name_with_naver",
        lambda _name: Verification("unverified"),
    )
    uncertain_response = client.post(
        "/api/analyze-with-attachments",
        data={"payload": json.dumps(payload)},
        files=[("files", ("brand.png", png_bytes(), "image/png"))],
    )
    candidate = uncertain_response.json()["transfer_candidates"][0]
    assert candidate["counterparty"] == "스타벅스"
    assert candidate["counterparty_verification"] == "unverified"

    monkeypatch.setattr(
        main,
        "verify_business_name_with_naver",
        lambda _name: Verification("unavailable"),
    )
    unavailable_response = client.post(
        "/api/analyze-with-attachments",
        data={"payload": json.dumps(payload)},
        files=[("files", ("brand.png", png_bytes(), "image/png"))],
    )
    candidate = unavailable_response.json()["transfer_candidates"][0]
    assert candidate["counterparty"] == "스타벅스"
    assert candidate["counterparty_verification"] == "unavailable"


def test_early_ocr_hides_known_brand_but_keeps_unknown_business(monkeypatch) -> None:
    monkeypatch.setattr(
        main,
        "ocr_service",
        FakeOCRService(
            "이체 완료\n예금주 스타벅스\n계좌번호 110-123-456789\n이체금액 30,000원"
        ),
    )
    known_response = client.post(
        "/api/ocr",
        files=[("files", ("known-brand.png", png_bytes(), "image/png"))],
    )
    assert known_response.status_code == 200
    assert known_response.json()["transfer_candidates"] == []

    monkeypatch.setattr(
        main,
        "ocr_service",
        FakeOCRService(
            "이체 완료\n예금주 주식회사 새봄상회\n계좌번호 110-123-456789\n이체금액 30,000원"
        ),
    )
    unknown_response = client.post(
        "/api/ocr",
        files=[("files", ("unknown-brand.png", png_bytes(), "image/png"))],
    )
    candidate = unknown_response.json()["transfer_candidates"][0]
    assert candidate["counterparty"] == "주식회사 새봄상회"
    assert candidate["counterparty_verification"] == "not_checked"
