import io
import json
import os
import asyncio
from contextlib import asynccontextmanager
from functools import partial

from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi import File, Form, HTTPException, UploadFile
from PIL import Image, UnidentifiedImageError
from starlette.concurrency import run_in_threadpool

from app.environment import load_server_environment
from app.schemas import (
    AnalyzeRequest,
    AnalyzeResponse,
    BankCandidatesRequest,
    BankCandidatesResponse,
    DamageReportDraftRequest,
    DamageReportDraftResponse,
    EcrmCrimeTypeRequest,
    EcrmCrimeTypeResponse,
    InstitutionContact,
    InstitutionContactRequest,
    OCRDocument,
    OCRResponse,
    TransferCandidate,
    TriageNextRequest,
    TriageNextResponse,
    TriageQuestion,
    TriageQuestionOption,
)
from app.services.analysis import analyze_case
from app.services.bank_inference import infer_bank_candidates
from app.services.case_facts import RawEvidence, build_case_facts, dedupe_transfer_candidates, evidence_id
from app.services.evidence_parser import ParsedTransferCandidate, parse_transfer_candidates
from app.services.external_lookup import lookup_institution_contact, verify_business_name_with_naver
from app.services.llm_report_draft import LunaReportDraftGenerator
from app.services.llm_ecrm_crime_type import LunaEcrmCrimeTypeClassifier
from app.services.ecrm_answers import EcrmAnswerRequest, generate_ecrm_answers
from app.services.document_conversion import DocumentConversionUnavailableError, convert_docx_to_pdf
from app.services.ocr import InvalidImageError, OCRService, OCRUnavailableError, mask_sensitive_data
from app.services.question_bank import select_next_question
from app.services.ocr_refinement import (
    LunaOCRRefiner,
    MAX_REVIEW_TEXT,
    build_structured_review,
    normalize_review_text,
    prepare_review_text,
    restore_review_text,
    restore_structured_review,
)

load_server_environment()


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
        *[origin.strip() for origin in os.getenv("CORS_ALLOW_ORIGINS", "").split(",") if origin.strip()],
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

MAX_OCR_FILES = 5
MAX_IMAGE_BYTES = 10 * 1024 * 1024
MAX_DOCUMENT_BYTES = 5 * 1024 * 1024
ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png"}
ocr_service = OCRService()
ocr_refiner = LunaOCRRefiner()
report_draft_generator = LunaReportDraftGenerator()
ecrm_crime_type_classifier = LunaEcrmCrimeTypeClassifier()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    preload_task = None
    if (
        os.getenv("OCR_PROVIDER", "local").strip().lower() != "openai"
        and os.getenv("OCR_PRELOAD_ON_STARTUP", "").strip().lower() in {"1", "true", "yes"}
    ):
        preload_task = asyncio.create_task(run_in_threadpool(ocr_service.prepare))
    try:
        yield
    finally:
        if preload_task is not None:
            await preload_task


app.router.lifespan_context = lifespan


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/documents/docx-to-pdf")
async def docx_to_pdf(file: UploadFile = File(...)) -> Response:
    if not (file.filename or "").lower().endswith(".docx"):
        raise HTTPException(status_code=415, detail="DOCX 파일만 PDF로 변환할 수 있어요.")
    content = await file.read(MAX_DOCUMENT_BYTES + 1)
    if len(content) > MAX_DOCUMENT_BYTES:
        raise HTTPException(status_code=413, detail="Word 파일은 5MB 이하만 변환할 수 있어요.")
    if not content.startswith(b"PK"):
        raise HTTPException(status_code=422, detail="올바른 DOCX 파일이 아니에요.")
    try:
        converted = await run_in_threadpool(convert_docx_to_pdf, content)
    except DocumentConversionUnavailableError as exc:
        raise HTTPException(
            status_code=503,
            detail="PDF 변환 기능을 준비하지 못했어요. Word 파일로 저장한 뒤 PDF로 변환해주세요.",
        ) from exc
    return Response(content=converted, media_type="application/pdf")


@app.post("/api/analyze", response_model=AnalyzeResponse)
def analyze(request: AnalyzeRequest) -> AnalyzeResponse:
    raw_text = request.ocr_text
    request = request.model_copy(update={"ocr_text": mask_sensitive_data(raw_text)})
    return analyze_case(request, raw_ocr_text=raw_text)


@app.post("/api/report-draft", response_model=DamageReportDraftResponse)
def create_report_draft(request: DamageReportDraftRequest) -> DamageReportDraftResponse:
    return report_draft_generator.generate(request)


@app.post("/api/ecrm-crime-type", response_model=EcrmCrimeTypeResponse)
def recommend_ecrm_crime_type(request: EcrmCrimeTypeRequest) -> EcrmCrimeTypeResponse:
    return ecrm_crime_type_classifier.classify(request)


@app.post("/api/ecrm-answers")
def ecrm_answers(request: EcrmAnswerRequest) -> dict:
    return generate_ecrm_answers(request)


@app.post("/api/bank-candidates", response_model=BankCandidatesResponse)
def bank_candidates(request: BankCandidatesRequest) -> BankCandidatesResponse:
    return BankCandidatesResponse(candidates=infer_bank_candidates(request.account))


@app.post("/api/institution-contact", response_model=InstitutionContact)
def institution_contact(request: InstitutionContactRequest) -> InstitutionContact:
    return lookup_institution_contact(request.organization)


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
                if option.visible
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
    *,
    verify_business_names: bool = False,
    tolerate_all_failures: bool = False,
) -> tuple[list[OCRDocument], str, list[TransferCandidate], list[RawEvidence]]:
    if not files:
        raise HTTPException(status_code=400, detail="분석할 이미지를 하나 이상 올려주세요.")
    if len(files) > MAX_OCR_FILES:
        raise HTTPException(status_code=413, detail=f"이미지는 최대 {MAX_OCR_FILES}장까지 올릴 수 있어요.")

    documents: list[OCRDocument] = []
    raw_texts: list[str] = []
    raw_documents: list[RawEvidence] = []
    transfer_candidates: list[TransferCandidate] = []
    failures: list[tuple[int, str]] = []
    for file in files:
        filename = file.filename or "uploaded-image"
        if file.content_type not in ALLOWED_IMAGE_TYPES:
            message = "JPG 또는 PNG 이미지만 올릴 수 있어요."
            failures.append((415, message))
            documents.append(OCRDocument(filename=filename, status="error", error=message))
            continue

        content = await file.read(MAX_IMAGE_BYTES + 1)
        if len(content) > MAX_IMAGE_BYTES:
            message = "이미지 한 장은 10MB 이하만 올릴 수 있어요."
            failures.append((413, message))
            documents.append(OCRDocument(filename=filename, status="error", error=message))
            continue

        try:
            with Image.open(io.BytesIO(content)) as image:
                image.verify()
                if image.format not in {"JPEG", "PNG"}:
                    raise InvalidImageError("JPG 또는 PNG 이미지만 올릴 수 있어요.")
            text = await run_in_threadpool(ocr_service.extract_text, content)
        except (UnidentifiedImageError, OSError, InvalidImageError):
            message = "이미지를 읽을 수 없어요. 선명한 JPG 또는 PNG를 올려주세요."
            failures.append((422, message))
            documents.append(OCRDocument(filename=filename, status="error", error=message))
            continue
        except OCRUnavailableError as exc:
            message = str(exc)
            failures.append((503, message))
            documents.append(OCRDocument(filename=filename, status="error", error=message))
            continue

        raw_texts.append(text)
        raw_documents.append(
            RawEvidence(
                evidence_id=evidence_id(filename, text),
                filename=filename,
                text=text,
            )
        )
        parsed_candidates = parse_transfer_candidates(
            text,
            filename,
        )
        reviewed_candidates = await run_in_threadpool(
            partial(
                _reviewable_transfer_candidates,
                parsed_candidates,
                verify_business_names=verify_business_names,
                lookup_institution_contacts=verify_business_names,
            )
        )
        transfer_candidates.extend(reviewed_candidates)
        documents.append(
            OCRDocument(
                filename=filename,
                text=mask_sensitive_data(text),
            )
        )

    if not raw_texts and failures and not tolerate_all_failures:
        status_code, detail = failures[0]
        raise HTTPException(status_code=status_code, detail=detail)
    deduplicated = dedupe_transfer_candidates(transfer_candidates)
    return documents, "\n\n".join(raw_texts), [item for item in deduplicated if isinstance(item, TransferCandidate)], raw_documents


def _reviewable_transfer_candidates(
    candidates: list[ParsedTransferCandidate],
    *,
    verify_business_names: bool,
    lookup_institution_contacts: bool = False,
) -> list[TransferCandidate]:
    reviewable: list[TransferCandidate] = []
    for candidate in candidates:
        verification_status = "not_checked"
        if candidate.counterparty_kind in {"known_business", "unverified_business"}:
            if verify_business_names:
                verification_status = verify_business_name_with_naver(
                    candidate.counterparty or ""
                ).status
                if verification_status == "confirmed_official":
                    continue
            elif candidate.counterparty_kind == "known_business":
                # The early OCR endpoint runs before external-search consent.
                # Locally known brands stay hidden until a consented server-side
                # verification can be attempted during final analysis.
                continue

        reviewable.append(
            TransferCandidate(
                id=candidate.id,
                source_filename=candidate.source_filename,
                bank=candidate.bank,
                account=candidate.account,
                amount=candidate.amount,
                occurred_at=candidate.occurred_at,
                counterparty=candidate.counterparty,
                counterparty_kind=candidate.counterparty_kind,
                counterparty_verification=verification_status,
                evidence_lines=list(candidate.evidence_lines),
                confidence=candidate.confidence,
                bank_candidates=infer_bank_candidates(candidate.account or "", parsed_bank=candidate.bank),
                institution_contact=(
                    lookup_institution_contact(
                        candidate.bank,
                        allow_external=lookup_institution_contacts,
                    )
                    if candidate.bank
                    else None
                ),
            )
        )
    return reviewable


@app.post("/api/ocr", response_model=OCRResponse)
async def ocr(files: list[UploadFile] = File(...), refine: bool = Form(False)) -> OCRResponse:
    documents, raw_ocr_text, transfer_candidates, raw_documents = await _extract_uploaded_documents(files)
    combined_text = "\n\n".join(document.text for document in documents)
    case_facts = build_case_facts(
        AnalyzeRequest(situation="victimized", has_attachment=True),
        documents=raw_documents,
        transfer_candidates=transfer_candidates,
    )
    if refine:
        if len(raw_ocr_text) > MAX_REVIEW_TEXT:
            raise HTTPException(status_code=422, detail="읽은 내용이 20,000자를 넘어요. 이미지 수를 줄여 다시 올려주세요.")
        normalized_text = normalize_review_text(raw_ocr_text)
        masked_text, private_values = prepare_review_text(normalized_text)
        result = await run_in_threadpool(ocr_refiner.refine, masked_text)
        restored_text = restore_review_text(result.text, private_values)
        structured_review = (
            restore_structured_review(result.structured_review, private_values)
            if result.structured_review is not None
            else build_structured_review(restored_text)
        )
        review_text = "\n\n".join(section.text for section in structured_review.sections)
        return OCRResponse(
            documents=documents,
            combined_text=raw_ocr_text,
            review_text=review_text,
            structured_review=structured_review,
            refinement_status=result.status,
            refinement_message=result.message,
            transfer_candidates=transfer_candidates,
            case_facts=case_facts,
        )
    return OCRResponse(
        documents=documents,
        combined_text=combined_text,
        review_text=combined_text,
        transfer_candidates=transfer_candidates,
        case_facts=case_facts,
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

    documents, raw_ocr_text, transfer_candidates, raw_documents = await _extract_uploaded_documents(
        files,
        verify_business_names=request.external_lookup_consent,
        tolerate_all_failures=True,
    )
    request = request.model_copy(
        update={
            "has_attachment": True,
            "attachment_count": len(documents),
            "ocr_text": "\n\n".join(document.text for document in documents),
        }
    )
    response = analyze_case(
        request,
        raw_ocr_text=raw_ocr_text,
        evidence_documents=tuple(raw_documents),
        transfer_candidates=tuple(transfer_candidates),
    )
    return response.model_copy(
        update={
            "display_ocr_text": raw_ocr_text,
            "ocr_documents": documents,
            "transfer_candidates": transfer_candidates,
        }
    )
