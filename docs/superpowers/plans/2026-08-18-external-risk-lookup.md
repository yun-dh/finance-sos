# External Risk Lookup Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Connect the existing analysis flow to Google Web Risk for URLs and NAVER API HUB for phone-number public-search evidence, then show explicit lookup states on the final results screen without claiming that a non-match is safe.

**Architecture:** FastAPI owns API keys, extracts raw URL/phone candidates in memory, calls each provider only after consent, and returns a structured `external_lookup` object alongside the existing RAG analysis. The frontend keeps the existing consent/analyzing flow and renders provider-specific evidence cards; external lookup failures remain partial failures and never replace the existing analysis.

**Tech Stack:** FastAPI, Pydantic, httpx, pytest, Next.js, React, TypeScript, Node test runner.

**Spec:** `docs/superpowers/specs/2026-08-18-external-risk-lookup-design.md`

## Global Constraints

- API keys remain server-side in `WEB_RISK_API_KEY`, `NAVER_API_HUB_CLIENT_ID`, and `NAVER_API_HUB_CLIENT_SECRET`.
- `external_lookup_consent=false` must not cause an external HTTP request.
- URL `not_detected` means “not found on the queried threat lists,” never “safe.”
- NAVER results are public-search evidence only and never a definitive fraud verdict.
- Raw phone numbers, URLs, OCR originals, API keys, and provider error bodies must not be logged or returned.
- Existing OCR, RAG retrieval, victimized flow, suspicious flow, and fallback behavior must continue to work.
- Police, JunkCall, and TheCall pages are not crawled or queried as undocumented APIs.

---

### Task 1: Define external lookup extraction and response contracts

**Files:**
- Create: `backend/app/services/external_lookup.py`
- Modify: `backend/app/schemas.py`
- Test: `backend/tests/test_external_lookup.py`

**Interfaces:**
- Produces `extract_lookup_targets(additional_info: dict[str, str], ocr_text: str) -> LookupTargets`.
- Produces `ExternalLookup`, `ExternalURLResult`, and `ExternalPhoneResult` Pydantic models consumed by the analysis service and frontend.

- [x] **Step 1: Write the failing tests** for URL extraction, Korean phone normalization, duplicate removal, URL/phone display masking, and consent-disabled empty results.
- [x] **Step 2: Run `pytest -q backend/tests/test_external_lookup.py`** and confirm the new module/models are missing.
- [x] **Step 3: Implement the extraction helpers and Pydantic response models** with deterministic normalization and no network calls.
- [x] **Step 4: Run the focused tests** and confirm they pass.

### Task 2: Implement Web Risk and NAVER provider clients

**Files:**
- Modify: `backend/app/services/external_lookup.py`
- Test: `backend/tests/test_external_lookup.py`

**Interfaces:**
- `lookup_external_targets(request: AnalyzeRequest, raw_ocr_text: str = "") -> ExternalLookup`.
- Web Risk uses `GET https://webrisk.googleapis.com/v1/uris:search` with all three threat types and `key` from `WEB_RISK_API_KEY`.
- NAVER uses `GET https://naverapihub.apigw.ntruss.com/search/v1/webkr` with `query`, `display=3`, `start=1`, `format=json`, and the two documented headers.

- [x] **Step 1: Add failing provider tests** using an injected HTTP client or transport for Web Risk detected/not-detected/error and NAVER results/empty/error cases.
- [x] **Step 2: Run the focused provider tests** and confirm they fail for the expected missing behavior.
- [x] **Step 3: Implement timeout-bounded provider calls**, response parsing, HTML snippet cleanup, safe URL validation, and `unavailable` fallback for missing credentials/network/provider errors.
- [x] **Step 4: Add tests proving raw values are absent from response objects** and provider failures do not raise out of the lookup function.
- [x] **Step 5: Run the focused provider tests** and confirm they pass.

### Task 3: Wire consent, raw attachment OCR, and risk signal merging into FastAPI

**Files:**
- Modify: `backend/app/main.py`
- Modify: `backend/app/services/analysis.py`
- Modify: `backend/tests/test_analysis_api.py`
- Modify: `backend/tests/test_ocr_api.py`

**Interfaces:**
- Attachment OCR keeps its existing masked response but passes raw OCR text in memory to `analyze_case` only for URL/phone extraction.
- `AnalyzeResponse.external_lookup` is populated for consented requests.
- A Web Risk `detected` URL adds a signal and raises only `unclear` to at least `caution`; non-detected and NAVER results do not lower or automatically raise the risk level.

- [x] **Step 1: Add failing API tests** for no-call/no-result without consent, URL and phone results with consent, attachment OCR phone extraction, Web Risk detection signal, and provider failure preserving the base response.
- [x] **Step 2: Run the focused API tests** and confirm they fail before production changes.
- [x] **Step 3: Pass raw attachment OCR only through the function call boundary**, keeping the existing masked `ocr_text` response unchanged.
- [x] **Step 4: Call `lookup_external_targets` after the existing base analysis is assembled**, then merge the structured result and Web Risk signal without duplicating analysis logic.
- [x] **Step 5: Run the focused API/OCR tests** and confirm they pass.

### Task 4: Add typed frontend response rendering for external evidence

**Files:**
- Modify: `frontend/lib/api.ts`
- Modify: `frontend/app/page.tsx`
- Test: `frontend/tests/external-lookup.test.ts`

**Interfaces:**
- `AnalysisResult.external_lookup` mirrors the backend response model.
- The results page renders URL and phone cards with provider, status, masked value, and source links/snippets.

- [x] **Step 1: Write failing tests** for status labels and the result-page source markers.
- [x] **Step 2: Run `npm test -- tests/external-lookup.test.ts`** and confirm the new assertions fail.
- [x] **Step 3: Extend frontend types and add a small pure status-label helper** so UI copy is deterministic and testable.
- [x] **Step 4: Render an “외부 위험 정보 확인” section** only when consented lookup data exists, distinguishing `detected`, `not_detected`, `mentions_found`, `no_public_mentions`, and `unavailable`.
- [x] **Step 5: Run focused frontend tests and typecheck** and confirm they pass.

### Task 5: Document configuration and verify the integrated flow

**Files:**
- Modify: `frontend/.env.example`
- Modify: `backend/README.md`
- Modify: `README.md`

- [x] **Step 1: Document server-only environment variables**, provider limitations, consent behavior, and the meaning of non-match states.
- [x] **Step 2: Run `python -m pytest -q` from `backend`**.
- [x] **Step 3: Run `npm test`, `npm run typecheck`, and `npm run build` from `frontend`**.
- [x] **Step 4: Run `git diff --check` and inspect the final diff/status**.
