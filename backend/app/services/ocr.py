from __future__ import annotations

import os
import re
import shutil
import base64
from threading import Lock
from collections.abc import Mapping
from io import BytesIO
from pathlib import Path
from typing import Any, Callable

import httpx

from PIL import Image, UnidentifiedImageError

OPENAI_RESPONSES_URL = "https://api.openai.com/v1/responses"


def _response_output_text(payload: Any) -> str:
    if not isinstance(payload, dict):
        return ""
    direct = payload.get("output_text")
    if isinstance(direct, str) and direct.strip():
        return direct
    texts: list[str] = []
    for item in payload.get("output", []):
        if not isinstance(item, dict) or item.get("type") != "message":
            continue
        for block in item.get("content", []):
            if isinstance(block, dict) and block.get("type") == "output_text" and isinstance(block.get("text"), str):
                texts.append(block["text"])
    return "\n".join(texts)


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
RESIDENT_ID_PATTERN = re.compile(r"(?<!\d)\d{6}[- ]?[1-4]\d{6}(?!\d)")
CARD_PATTERN = re.compile(r"(?<!\d)(?:\d{4}[- ]?){3}\d{4}(?!\d)")
ACCOUNT_PATTERN = re.compile(r"(?<!\d)\d{2,4}[- ]\d{2,6}[- ]\d{2,8}(?!\d)")
EMAIL_PATTERN = re.compile(r"(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)+(?![\w.-])")
OFFICIAL_SHORT_CONTACTS = {"112", "118", "1332", "1394"}
OCR_MODEL_DIRECTORIES = (
    "PP-OCRv5_mobile_det_onnx",
    "korean_PP-OCRv5_mobile_rec_onnx",
)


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


def _configure_ocr_cache() -> Path:
    """Configure a persistent, optionally overridable local model cache."""

    configured_cache = os.environ.get("FINANCE_SOS_OCR_CACHE_DIR", "").strip()
    if configured_cache:
        cache_home = Path(configured_cache).expanduser()
        os.environ["PADDLE_PDX_CACHE_HOME"] = str(cache_home)
    else:
        existing_cache = os.environ.get("PADDLE_PDX_CACHE_HOME", "").strip()
        cache_home = (
            Path(existing_cache).expanduser()
            if existing_cache
            else Path.home() / ".cache" / "finance-sos-paddlex"
        )
        os.environ.setdefault("PADDLE_PDX_CACHE_HOME", str(cache_home))

    cache_home.mkdir(parents=True, exist_ok=True)
    matplotlib_cache = os.environ.get("MPLCONFIGDIR", "").strip()
    matplotlib_home = (
        Path(matplotlib_cache).expanduser()
        if matplotlib_cache
        else cache_home.parent / "finance-sos-matplotlib"
    )
    matplotlib_home.mkdir(parents=True, exist_ok=True)
    os.environ["MPLCONFIGDIR"] = str(matplotlib_home)

    official_models = cache_home / "official_models"
    for model_directory in OCR_MODEL_DIRECTORIES:
        path = official_models / model_directory
        if path.is_dir() and not any(candidate.is_file() for candidate in path.rglob("*")):
            shutil.rmtree(path)

    return cache_home


def _create_local_pipeline() -> Any:
    _configure_ocr_cache()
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
    def __init__(
        self,
        pipeline: Any | None = None,
        pipeline_factory: Callable[[], Any] | None = None,
        vision_extractor: Callable[[bytes, str], str] | None = None,
    ) -> None:
        self._pipeline = pipeline
        self._pipeline_factory = pipeline_factory or _create_local_pipeline
        self._vision_extractor = vision_extractor or _extract_with_openai_vision
        self._pipeline_lock = Lock()

    def prepare(self) -> None:
        """Load the OCR model ahead of the first upload request."""
        if self._pipeline is not None:
            return
        with self._pipeline_lock:
            if self._pipeline is None:
                self._pipeline = self._pipeline_factory()

    def extract_text(self, image_bytes: bytes) -> str:
        try:
            with Image.open(BytesIO(image_bytes)) as image:
                image.load()
                rgb_image = image.convert("RGB")
                mime_type = Image.MIME.get(image.format or "", "image/png")
        except (UnidentifiedImageError, OSError) as exc:
            raise InvalidImageError("읽을 수 없는 이미지입니다.") from exc

        if os.getenv("OCR_PROVIDER", "local").strip().lower() == "openai":
            return self._vision_extractor(image_bytes, mime_type)

        try:
            self.prepare()
            pipeline = self._pipeline
            if pipeline is None:
                raise OCRUnavailableError("로컬 OCR 모델을 준비하지 못했어요.")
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


def _extract_with_openai_vision(image_bytes: bytes, mime_type: str) -> str:
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise OCRUnavailableError("OpenAI OCR를 사용하려면 OPENAI_API_KEY가 필요해요.")

    image_data = base64.b64encode(image_bytes).decode("ascii")
    payload = {
        "model": os.getenv("OPENAI_OCR_MODEL", "gpt-5.6-luna"),
        "input": [{
            "role": "user",
            "content": [
                {
                    "type": "input_text",
                    "text": (
                        "이미지에서 신고·상담에 필요한 사실만 정확히 추출하세요. "
                        "전화번호, 계좌번호, 금액, 날짜, URL, 상대방 이름·아이디, "
                        "거래·연락 내용처럼 의미 있는 정보만 원문 그대로 줄바꿈해 반환하세요. "
                        "휴대폰 메뉴, 상태 표시줄, 내비게이션, 장식 문구는 제외하세요. "
                        "추측하거나 요약하지 말고, 읽을 수 없는 값은 만들지 마세요."
                    ),
                },
                {"type": "input_image", "image_url": f"data:{mime_type};base64,{image_data}", "detail": "high"},
            ],
        }],
    }
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    try:
        with httpx.Client() as client:
            response = client.post(OPENAI_RESPONSES_URL, headers=headers, json=payload, timeout=60.0)
        response.raise_for_status()
        text = _response_output_text(response.json()).strip()
    except (httpx.HTTPError, ValueError, TypeError) as exc:
        raise OCRUnavailableError("OpenAI OCR를 실행하지 못했어요.") from exc
    if not text:
        raise OCRUnavailableError("OpenAI OCR 결과가 비어 있어요.")
    return text
