from __future__ import annotations

import re
import os
import tempfile
from collections.abc import Mapping
from io import BytesIO
from typing import Any, Callable
from urllib.parse import urlsplit, urlunsplit

from PIL import Image, UnidentifiedImageError


class OCRUnavailableError(RuntimeError):
    """Raised when the local OCR runtime or model is not installed."""


class InvalidImageError(ValueError):
    """Raised when an uploaded file is not a readable image."""


PHONE_PATTERN = re.compile(
    r"(?<!\d)(?:"
    r"01[016789][- ]?\d{3,4}[- ]?\d{4}"
    r"|070[- ]?\d{4}[- ]?\d{4}"
    r"|02[- ]?\d{3,4}[- ]?\d{4}"
    r"|0(?:3[1-3]|4[1-4]|5[1-5]|6[1-4])[- ]?\d{3,4}[- ]?\d{4}"
    r"|050[2-8][- ]?\d{3,4}[- ]?\d{4}"
    r"|(?:060|080)[- ]?\d{3,4}[- ]?\d{4}"
    r")(?!\d)"
)
URL_PATTERN = re.compile(
    r"(?<![@\w])(?:"
    r"(?:https?://|www\.)[^\s<>\[\]{}\"']+"
    r"|(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,24}"
    r"(?::\d{2,5})?(?:/[^\s<>\[\]{}\"']*)?"
    r")",
    re.IGNORECASE,
)
RESIDENT_ID_PATTERN = re.compile(r"(?<!\d)\d{6}[- ]?[1-4]\d{6}(?!\d)")
CARD_PATTERN = re.compile(r"(?<!\d)(?:\d{4}[- ]?){3}\d{4}(?!\d)")
ACCOUNT_PATTERN = re.compile(r"(?<!\d)\d{2,4}[- ]\d{2,6}[- ]\d{2,8}(?!\d)")
EMAIL_PATTERN = re.compile(r"(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)+(?![\w.-])")
OFFICIAL_SHORT_CONTACTS = {"112", "118", "1332", "1394"}
MAX_PHONE_CANDIDATES = 50
MAX_URL_CANDIDATES = 20
TRAILING_URL_PUNCTUATION = ".,;:!?\u2026\u3002\uff0c\uff01\uff1f)]}>\"'"
NON_URL_FILE_SUFFIXES = {
    "doc",
    "docx",
    "gif",
    "jpeg",
    "jpg",
    "js",
    "jsx",
    "pdf",
    "png",
    "ppt",
    "pptx",
    "py",
    "ts",
    "tsx",
    "txt",
    "xls",
    "xlsx",
}


def _format_domestic_phone_number(value: str) -> str:
    digits = re.sub(r"\D", "", value)
    if digits.startswith("02"):
        prefix_length = 2
    elif digits.startswith("050") and len(digits) >= 4:
        prefix_length = 4
    else:
        prefix_length = 3

    subscriber = digits[prefix_length:]
    if len(subscriber) == 7:
        middle, last = subscriber[:3], subscriber[3:]
    elif len(subscriber) == 8:
        middle, last = subscriber[:4], subscriber[4:]
    else:
        return value.strip().replace(" ", "-")
    return f"{digits[:prefix_length]}-{middle}-{last}"


def normalize_phone_candidate(value: str) -> str | None:
    """Normalize one domestic phone value, rejecting surrounding free text."""

    stripped = value.strip()
    match = PHONE_PATTERN.fullmatch(stripped)
    return _format_domestic_phone_number(match.group(0)) if match else None


def extract_phone_candidates(text: str) -> list[str]:
    """Return ordered, de-duplicated phone candidates before OCR text masking."""

    candidates: list[str] = []
    seen: set[str] = set()
    for match in PHONE_PATTERN.finditer(text):
        candidate = _format_domestic_phone_number(match.group(0))
        if candidate in seen:
            continue
        seen.add(candidate)
        candidates.append(candidate)
        if len(candidates) >= MAX_PHONE_CANDIDATES:
            break
    return candidates


def normalize_url_candidate(value: str) -> str | None:
    """Normalize an HTTP(S) URL without inventing paths or query values."""

    candidate = value.strip().rstrip(TRAILING_URL_PUNCTUATION)
    if not candidate:
        return None
    has_explicit_location = bool(
        re.match(r"^(?:https?://|www\.)", candidate, re.IGNORECASE)
    )
    if (
        not has_explicit_location
        and candidate.rsplit(".", 1)[-1].casefold() in NON_URL_FILE_SUFFIXES
    ):
        return None
    if not re.match(r"^https?://", candidate, re.IGNORECASE):
        candidate = f"https://{candidate}"

    try:
        parsed = urlsplit(candidate)
        port = parsed.port
    except ValueError:
        return None
    if parsed.scheme.casefold() not in {"http", "https"} or not parsed.hostname:
        return None
    if parsed.username or parsed.password:
        return None
    if "." not in parsed.hostname:
        return None

    try:
        hostname = parsed.hostname.encode("idna").decode("ascii").casefold()
    except UnicodeError:
        return None
    host = f"[{hostname}]" if ":" in hostname else hostname
    default_port = (parsed.scheme.casefold() == "http" and port == 80) or (
        parsed.scheme.casefold() == "https" and port == 443
    )
    netloc = host if port is None or default_port else f"{host}:{port}"
    return urlunsplit(
        (parsed.scheme.casefold(), netloc, parsed.path, parsed.query, "")
    )


def extract_url_candidates(text: str) -> list[str]:
    """Return ordered, normalized URL candidates before OCR text reuse."""

    candidates: list[str] = []
    seen: set[str] = set()
    for match in URL_PATTERN.finditer(text):
        candidate = normalize_url_candidate(match.group(0))
        if not candidate or candidate in seen:
            continue
        seen.add(candidate)
        candidates.append(candidate)
        if len(candidates) >= MAX_URL_CANDIDATES:
            break
    return candidates


def _mask_account_number(match: re.Match[str]) -> str:
    value = match.group(0)
    groups = re.split(r"[- ]", value)

    if len(groups) == 3 and len(groups[0]) == 4:
        year, month, day = groups
        if (
            year.isdigit()
            and 1900 <= int(year) <= 2099
            and month.isdigit()
            and 1 <= int(month) <= 12
            and day.isdigit()
            and 1 <= int(day) <= 31
        ):
            return value

    if groups and all(group in OFFICIAL_SHORT_CONTACTS for group in groups):
        return value

    return "[계좌번호]"


def mask_sensitive_data(text: str) -> str:
    """Remove common personal and financial identifiers before reuse by analysis."""

    masked = RESIDENT_ID_PATTERN.sub("[주민등록번호]", text)
    masked = CARD_PATTERN.sub("[카드번호]", masked)
    masked = PHONE_PATTERN.sub("[전화번호]", masked)
    masked = ACCOUNT_PATTERN.sub(_mask_account_number, masked)
    return EMAIL_PATTERN.sub("[이메일]", masked)


def _result_value(result: Any, key: str) -> Any:
    if isinstance(result, Mapping):
        return result.get(key)

    try:
        return result[key]
    except (KeyError, TypeError, IndexError):
        return getattr(result, key, None)


def _texts_from_pipeline_result(results: Any) -> list[str]:
    texts: list[str] = []
    for result in results:
        recognized = _result_value(result, "rec_texts") or []
        if isinstance(recognized, str):
            recognized = [recognized]
        texts.extend(str(text).strip() for text in recognized if str(text).strip())
    return texts


def _create_local_pipeline() -> Any:
    os.environ.setdefault(
        "PADDLE_PDX_CACHE_HOME",
        os.path.join(tempfile.gettempdir(), "finance-sos-paddlex"),
    )
    os.environ.setdefault(
        "MPLCONFIGDIR",
        os.path.join(tempfile.gettempdir(), "finance-sos-matplotlib"),
    )
    try:
        import numpy as np
        from paddleocr import PaddleOCR
    except ImportError as exc:
        raise OCRUnavailableError(
            "로컬 OCR을 사용하려면 paddleocr와 onnxruntime을 설치해야 합니다."
        ) from exc

    # The ONNXRuntime backend keeps this CPU-first implementation usable on
    # macOS as well as the Linux container used for deployment.
    pipeline = PaddleOCR(
        text_detection_model_name="PP-OCRv5_mobile_det",
        text_recognition_model_name="korean_PP-OCRv5_mobile_rec",
        use_doc_orientation_classify=False,
        use_doc_unwarping=False,
        use_textline_orientation=False,
        engine="onnxruntime",
    )
    pipeline._finance_sos_numpy = np  # type: ignore[attr-defined]
    return pipeline


class OCRService:
    def __init__(self, pipeline: Any | None = None, pipeline_factory: Callable[[], Any] | None = None) -> None:
        self._pipeline = pipeline
        self._pipeline_factory = pipeline_factory or _create_local_pipeline

    def extract_text(self, image_bytes: bytes) -> str:
        try:
            with Image.open(BytesIO(image_bytes)) as image:
                image.load()
                rgb_image = image.convert("RGB")
        except (UnidentifiedImageError, OSError) as exc:
            raise InvalidImageError("읽을 수 없는 이미지입니다.") from exc

        try:
            pipeline = self._pipeline or self._pipeline_factory()
        except OCRUnavailableError:
            raise
        except Exception as exc:
            raise OCRUnavailableError("로컬 OCR 모델을 준비하지 못했어요.") from exc
        self._pipeline = pipeline
        numpy = getattr(pipeline, "_finance_sos_numpy", None)
        if numpy is None:
            try:
                import numpy as np
            except ImportError as exc:
                raise OCRUnavailableError("OCR 실행에 필요한 numpy가 설치되지 않았습니다.") from exc
            numpy = np

        results = pipeline.predict(numpy.asarray(rgb_image))
        return "\n".join(_texts_from_pipeline_result(results))
