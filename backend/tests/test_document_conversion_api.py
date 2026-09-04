from fastapi.testclient import TestClient

from app import main
from app.services.document_conversion import _replace_docx_font
import io
import zipfile


client = TestClient(main.app)


def test_pdf_conversion_copy_replaces_missing_korean_font_in_docx_xml():
    source = io.BytesIO()
    with zipfile.ZipFile(source, "w") as archive:
        archive.writestr("word/document.xml", '<w:rFonts w:eastAsia="Malgun Gothic"/>')
        archive.writestr("word/media/image.png", b"image")

    converted = _replace_docx_font(source.getvalue(), "Apple SD Gothic Neo")

    with zipfile.ZipFile(io.BytesIO(converted)) as archive:
        assert "Apple SD Gothic Neo" in archive.read("word/document.xml").decode()
        assert "Malgun Gothic" not in archive.read("word/document.xml").decode()
        assert archive.read("word/media/image.png") == b"image"


def test_docx_to_pdf_returns_converted_pdf(monkeypatch):
    expected = b"%PDF-1.7\nconverted"

    monkeypatch.setattr(main, "convert_docx_to_pdf", lambda content: expected)

    response = client.post(
        "/api/documents/docx-to-pdf",
        files={
            "file": (
                "kisa.docx",
                b"PK\x03\x04fake-docx",
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )

    assert response.status_code == 200
    assert response.content == expected
    assert response.headers["content-type"] == "application/pdf"


def test_docx_to_pdf_rejects_non_docx_upload():
    response = client.post(
        "/api/documents/docx-to-pdf",
        files={"file": ("note.txt", b"plain text", "text/plain")},
    )

    assert response.status_code == 415
    assert response.json()["detail"] == "DOCX 파일만 PDF로 변환할 수 있어요."


def test_docx_to_pdf_reports_converter_unavailable(monkeypatch):
    def unavailable(_: bytes) -> bytes:
        raise main.DocumentConversionUnavailableError("LibreOffice unavailable")

    monkeypatch.setattr(main, "convert_docx_to_pdf", unavailable)

    response = client.post(
        "/api/documents/docx-to-pdf",
        files={
            "file": (
                "kisa.docx",
                b"PK\x03\x04fake-docx",
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )

    assert response.status_code == 503
    assert response.json()["detail"] == "PDF 변환 기능을 준비하지 못했어요. Word 파일로 저장한 뒤 PDF로 변환해주세요."
