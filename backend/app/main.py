import io
import json

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi import File, Form, HTTPException, UploadFile
from PIL import Image, UnidentifiedImageError
from starlette.concurrency import run_in_threadpool

from app.schemas import AnalyzeRequest, AnalyzeResponse, OCRDocument, OCRResponse
from app.services.analysis import analyze_case
from app.services.ocr import (
    InvalidImageError,
    OCRService,
    OCRUnavailableError,
    extract_phone_candidates,
    extract_url_candidates,
    mask_sensitive_data,
)


app = FastAPI(
    title="금융 SOS API",
    version="0.1.0",
    description="금융사기 의심 상황 분석 API 골격",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

MAX_OCR_FILES = 5
MAX_IMAGE_BYTES = 10 * 1024 * 1024
ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png"}
ocr_service = OCRService()


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/analyze", response_model=AnalyzeResponse)
def analyze(request: AnalyzeRequest) -> AnalyzeResponse:
    return analyze_case(request)


async def _extract_uploaded_documents(files: list[UploadFile]) -> list[OCRDocument]:
    if not files:
        raise HTTPException(status_code=400, detail="분석할 이미지를 하나 이상 올려주세요.")
    if len(files) > MAX_OCR_FILES:
        raise HTTPException(status_code=413, detail=f"이미지는 최대 {MAX_OCR_FILES}장까지 올릴 수 있어요.")

    documents: list[OCRDocument] = []
    for file in files:
        if file.content_type not in ALLOWED_IMAGE_TYPES:
            raise HTTPException(status_code=415, detail="JPG 또는 PNG 이미지만 올릴 수 있어요.")

        content = await file.read(MAX_IMAGE_BYTES + 1)
        if len(content) > MAX_IMAGE_BYTES:
            raise HTTPException(status_code=413, detail="이미지 한 장은 10MB 이하만 올릴 수 있어요.")

        try:
            with Image.open(io.BytesIO(content)) as image:
                image.verify()
                if image.format not in {"JPEG", "PNG"}:
                    raise HTTPException(status_code=415, detail="JPG 또는 PNG 이미지만 올릴 수 있어요.")
            text = await run_in_threadpool(ocr_service.extract_text, content)
        except (UnidentifiedImageError, OSError, InvalidImageError) as exc:
            raise HTTPException(status_code=422, detail="이미지를 읽을 수 없어요. 선명한 JPG 또는 PNG를 올려주세요.") from exc
        except OCRUnavailableError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

        documents.append(
            OCRDocument(
                filename=file.filename or "uploaded-image",
                text=mask_sensitive_data(text),
                url_candidates=extract_url_candidates(text),
                phone_candidates=extract_phone_candidates(text),
            )
        )

    return documents


@app.post("/api/ocr", response_model=OCRResponse)
async def ocr(files: list[UploadFile] = File(...)) -> OCRResponse:
    documents = await _extract_uploaded_documents(files)
    url_candidates = list(
        dict.fromkeys(
            candidate
            for document in documents
            for candidate in document.url_candidates
        )
    )
    phone_candidates = list(
        dict.fromkeys(
            candidate
            for document in documents
            for candidate in document.phone_candidates
        )
    )
    return OCRResponse(
        documents=documents,
        combined_text="\n\n".join(document.text for document in documents),
        url_candidates=url_candidates,
        phone_candidates=phone_candidates,
    )


@app.post("/api/analyze-with-attachments", response_model=AnalyzeResponse)
async def analyze_with_attachments(
    payload: str = Form(...),
    files: list[UploadFile] = File(...),
) -> AnalyzeResponse:
    try:
        request = AnalyzeRequest.model_validate(json.loads(payload))
    except (json.JSONDecodeError, TypeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail="분석 요청 형식이 올바르지 않아요.") from exc

    documents = await _extract_uploaded_documents(files)
    url_candidates = list(
        dict.fromkeys(
            candidate
            for document in documents
            for candidate in document.url_candidates
        )
    )
    phone_candidates = list(
        dict.fromkeys(
            candidate
            for document in documents
            for candidate in document.phone_candidates
        )
    )
    request = request.model_copy(
        update={
            "has_attachment": True,
            "attachment_count": len(documents),
            "ocr_text": "\n\n".join(document.text for document in documents),
            "ocr_url_candidates": url_candidates,
            "ocr_phone_candidates": phone_candidates,
            "perform_external_checks": request.perform_external_checks
            or bool(url_candidates or phone_candidates),
        }
    )
    result = await run_in_threadpool(analyze_case, request)
    return result.model_copy(
        update={
            "ocr_url_candidates": url_candidates,
            "ocr_phone_candidates": phone_candidates,
        }
    )
