import io
import os
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path


class DocumentConversionUnavailableError(RuntimeError):
    pass


def _available_korean_font() -> str:
    configured = os.getenv("KOREAN_DOCUMENT_FONT", "").strip()
    if configured:
        return configured
    try:
        result = subprocess.run(
            ["fc-match", "-f", "%{family}", "sans-serif:lang=ko"],
            capture_output=True,
            check=False,
            timeout=5,
        )
        family = result.stdout.decode("utf-8", errors="ignore").split(",", 1)[0].strip()
        if result.returncode == 0 and family:
            return family
    except (OSError, subprocess.TimeoutExpired):
        pass
    return "Noto Sans CJK KR"


def _replace_docx_font(content: bytes, replacement: str) -> bytes:
    source = io.BytesIO(content)
    output = io.BytesIO()
    with zipfile.ZipFile(source) as input_archive, zipfile.ZipFile(output, "w") as output_archive:
        for item in input_archive.infolist():
            data = input_archive.read(item.filename)
            if item.filename.startswith("word/") and item.filename.endswith(".xml"):
                data = data.replace(b"Malgun Gothic", replacement.encode("utf-8"))
            output_archive.writestr(item, data)
    return output.getvalue()


def _find_soffice() -> str | None:
    configured = os.getenv("LIBREOFFICE_BINARY", "").strip()
    candidates = [
        configured,
        shutil.which("soffice") or "",
        "/Applications/LibreOffice.app/Contents/MacOS/soffice",
        "/usr/bin/libreoffice",
        "/usr/bin/soffice",
    ]
    return next((candidate for candidate in candidates if candidate and Path(candidate).is_file()), None)


def convert_docx_to_pdf(content: bytes) -> bytes:
    soffice = _find_soffice()
    if soffice is None:
        raise DocumentConversionUnavailableError("LibreOffice is not installed")

    with tempfile.TemporaryDirectory(prefix="finance-sos-docx-") as temp_dir:
        workspace = Path(temp_dir)
        source = workspace / "kisa-privacy-complaint.docx"
        output = workspace / "kisa-privacy-complaint.pdf"
        try:
            source.write_bytes(_replace_docx_font(content, _available_korean_font()))
        except (OSError, zipfile.BadZipFile) as exc:
            raise DocumentConversionUnavailableError("Invalid DOCX archive") from exc
        profile = workspace / "libreoffice-profile"
        try:
            result = subprocess.run(
                [
                    soffice,
                    "--headless",
                    f"-env:UserInstallation={profile.as_uri()}",
                    "--convert-to",
                    "pdf",
                    "--outdir",
                    str(workspace),
                    str(source),
                ],
                capture_output=True,
                check=False,
                timeout=30,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise DocumentConversionUnavailableError("LibreOffice conversion failed") from exc

        if result.returncode != 0 or not output.exists():
            raise DocumentConversionUnavailableError("LibreOffice did not create a PDF")
        converted = output.read_bytes()
        if not converted.startswith(b"%PDF"):
            raise DocumentConversionUnavailableError("Converted file is not a PDF")
        return converted
