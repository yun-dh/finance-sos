import io
import json

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi import File, Form, HTTPException, UploadFile
from PIL import Image, UnidentifiedImageError
from starlette.concurrency import run_in_threadpool

from app.schemas import (
    AnalyzeRequest,
    AnalyzeResponse,
    OCRDocument,
    OCRResponse,
    TriageNextRequest,
    TriageNextResponse,
    TriageQuestion,
    TriageQuestionOption,
)
from app.services.analysis import analyze_case
from app.services.ocr import InvalidImageError, OCRService, OCRUnavailableError, mask_sensitive_data
from app.services.question_bank import select_next_question
from app.services.ocr_refinement import LunaOCRRefiner, MAX_REVIEW_TEXT, prepare_review_text, restore_review_text


app = FastAPI(
    title="금융 SOS API",
    version="0.1.0",
    description="금융사기 의심 상황 분석 API 골격",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:3002",
        "http://127.0.0.1:3002",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

MAX_OCR_FILES = 5
MAX_IMAGE_BYTES = 10 * 1024 * 1024
ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png"}
ocr_service = OCRService()
ocr_refiner = LunaOCRRefiner()


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/analyze", response_model=AnalyzeResponse)
def analyze(request: AnalyzeRequest) -> AnalyzeResponse:
    raw_text = request.ocr_text
    request = request.model_copy(update={"ocr_text": mask_sensitive_data(raw_text)})
    return analyze_case(request, raw_ocr_text=raw_text)


@app.post("/api/triage/next", response_model=TriageNextResponse)
def triage_next(request: TriageNextRequest) -> TriageNextResponse:
    selection = select_next_question(request)
    next_question = None
    if selection.question is not None:
        next_question = TriageQuestion(
            id=selection.question.id,
            text=selection.question.text,
            options=[
                TriageQuestionOption(id=option.id, label=option.label)
                for option in selection.question.options
            ],
            multi=selection.question.multi,
            helper=selection.question.helper,
            target_fields=list(selection.question.target_fields),
        )

    return TriageNextResponse(
        profile={
            field: list(values)
            for field, values in selection.profile.as_dict().items()
        },
        next_question=next_question,
        triage_complete=selection.triage_complete,
        remaining_question_count=selection.remaining_question_count,
    )


async def _extract_uploaded_documents(
    files: list[UploadFile],
) -> tuple[list[OCRDocument], str]:
    if not files:
        raise HTTPException(status_code=400, detail="분석할 이미지를 하나 이상 올려주세요.")
    if len(files) > MAX_OCR_FILES:
        raise HTTPException(status_code=413, detail=f"이미지는 최대 {MAX_OCR_FILES}장까지 올릴 수 있어요.")

    documents: list[OCRDocument] = []
    raw_texts: list[str] = []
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

        raw_texts.append(text)
        documents.append(
            OCRDocument(
                filename=file.filename or "uploaded-image",
                text=mask_sensitive_data(text),
            )
        )

    return documents, "\n\n".join(raw_texts)


@app.post("/api/ocr", response_model=OCRResponse)
async def ocr(files: list[UploadFile] = File(...), refine: bool = Form(False)) -> OCRResponse:
    documents, raw_ocr_text = await _extract_uploaded_documents(files)
    combined_text = "\n\n".join(document.text for document in documents)
    if refine:
        if len(raw_ocr_text) > MAX_REVIEW_TEXT:
            raise HTTPException(status_code=422, detail="읽은 내용이 20,000자를 넘어요. 이미지 수를 줄여 다시 올려주세요.")
        masked_text, private_values = prepare_review_text(raw_ocr_text)
        result = await run_in_threadpool(ocr_refiner.refine, masked_text)
        return OCRResponse(
            documents=documents,
            combined_text=raw_ocr_text,
            review_text=restore_review_text(result.text, private_values),
            refinement_status=result.status,
            refinement_message=result.message,
        )
    return OCRResponse(documents=documents, combined_text=combined_text, review_text=combined_text)


@app.post("/api/analyze-with-attachments", response_model=AnalyzeResponse)
async def analyze_with_attachments(
    payload: str = Form(...),
    files: list[UploadFile] = File(...),
) -> AnalyzeResponse:
    try:
        request = AnalyzeRequest.model_validate(json.loads(payload))
    except (json.JSONDecodeError, TypeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail="분석 요청 형식이 올바르지 않아요.") from exc

    documents, raw_ocr_text = await _extract_uploaded_documents(files)
    request = request.model_copy(
        update={
            "has_attachment": True,
            "attachment_count": len(documents),
            "ocr_text": "\n\n".join(document.text for document in documents),
        }
    )
    response = analyze_case(request, raw_ocr_text=raw_ocr_text)
    return response.model_copy(update={"display_ocr_text": raw_ocr_text})
