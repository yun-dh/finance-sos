# Official Case Catalog Cleanup Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 공식 원문으로 검증되는 독립 사기 사례만 활성 RAG 카탈로그에 남기고, 중복·미확인 사례·주의보 오표기·날짜 오류를 정리한 뒤 부족한 8개 영역을 보완한다.

**Architecture:** 활성 사례 JSON은 `backend/data/cases/`만 읽는다. 원문과 맞지 않는 레코드는 `backend/data/case_quarantine/unverified_cases.json`으로 옮겨 보존하고 검색에서는 제외한다. 검증기는 사례 내부의 근거 메타데이터를 검사하며 별도 출처 매니페스트는 요구하지 않는다.

**Tech Stack:** Python 3.13, pytest, JSON, TF-IDF.

**Spec:** `docs/superpowers/specs/2026-08-27-case-catalog-cleanup-design.md`

## Global Constraints

- 공식 HTTPS 원문에서 최소 세 개의 관찰 요소가 확인된 사례만 활성화한다.
- 공식 경고 자료는 실제 피해 행동이 확인되지 않으면 `victim_actions: []`로 둔다.
- 게시일이 없으면 `published_at: null`과 `retrieved_at`을 사용한다.
- `frontend/next-env.d.ts`, 공모전 `.hwpx`, 원래 작업공간의 미추적 파일은 수정하지 않는다.

---

### Task 1: Evidence metadata and date model

**Files:**
- Modify: `backend/scripts/validate_case_catalog.py`
- Modify: `backend/tests/test_case_catalog_validation.py`

**Produces:** `evidence_type`, `evidence_summary`, `verification_status`, `verified_at`, optional `retrieved_at` validation.

- [ ] Write a failing test that accepts a case with `published_at: null` and a valid `retrieved_at`.
- [ ] Write a failing test that rejects `official_warning` when `victim_actions` contains a completed action.
- [ ] Run `pytest backend/tests/test_case_catalog_validation.py -q` and verify both fail because the behavior is absent.
- [ ] Add the three allowed evidence types, the required evidence fields, null-date validation, and warning action validation.
- [ ] Re-run the focused tests and commit the green change.

### Task 2: Remove obsolete manifest coupling and isolate quarantine

**Files:**
- Modify: `backend/scripts/validate_case_catalog.py`
- Modify: `backend/tests/test_case_catalog_validation.py`
- Modify: `backend/tests/test_retrieval.py`
- Create: `backend/data/case_quarantine/unverified_cases.json`
- Create: `backend/tests/fixtures/retired_case_ids.json`

**Produces:** validator that checks case-local provenance and retired IDs; quarantine directory never read by `CaseRetriever`.

- [ ] Write a failing test asserting a valid catalog does not need a source manifest.
- [ ] Write a failing test asserting a high-match JSON record below `case_quarantine/` is not returned by `CaseRetriever`.
- [ ] Run focused tests and verify the manifest test fails for the current implementation.
- [ ] Delete manifest-only checks, retain official-domain checks, and add optional retired-ID fixture validation.
- [ ] Add empty quarantine and retired-ID JSON files, then run the focused tests to green.

### Task 3: Merge confirmed duplicate pairs

**Files:**
- Modify: the active JSON files containing the four IDs below
- Modify: `backend/tests/fixtures/retired_case_ids.json`
- Modify: `backend/tests/test_case_catalog_validation.py`
- Modify: `docs/data/current-case-source-audit.md`

**Keeps:** `kisa_government_support_pdf_malware_001`, `kisa_travel_booking_card_phishing_001`.

**Retires:** `kisa_oil_support_fake_pdf_001`, `kisa_hotel_booking_card_verification_001`.

- [ ] Write a failing test that reports an active ID present in the retired-ID fixture.
- [ ] Run it to verify it fails because the validator does not yet receive the fixture.
- [ ] Add the fixture parameter, remove exactly the two duplicates, and merge only non-conflicting canonical search features.
- [ ] Record both same-source/same-flow merger decisions in the audit and run validation plus retrieval tests.

### Task 4: Replace or quarantine the sixteen unverified records

**Files:**
- Modify: affected `backend/data/cases/*.json`
- Modify: `backend/data/case_quarantine/unverified_cases.json`
- Modify: `docs/data/current-case-source-audit.md`

**Produces:** every active record has `verification_status: "verified"`; each retained record is directly supported by its own official source.

- [ ] Write a failing test that runs the real active catalog through the validator and expects no unverified record error.
- [ ] Verify the test fails before data cleanup.
- [ ] For each audited unverified ID, replace its source and reduce its flow to direct wording when possible; otherwise move it intact to quarantine with `quarantine_reason`, `previous_source_url`, and `reviewed_at`.
- [ ] Update the audit with the exact decision and source evidence for all sixteen records.
- [ ] Run the real catalog validator and confirm no active unverified case remains.

### Task 5: Correct warning semantics and ECRM dates

**Files:**
- Modify: active `backend/data/cases/*.json`
- Modify: `docs/data/current-case-source-audit.md`

**Produces:** source-based `evidence_type`; no warning record claims unsupported completed action or compromise state.

- [ ] Write a failing real-catalog test for warning `victim_actions`.
- [ ] Verify it fails before correcting data.
- [ ] Classify all active sources as `observed_incident`, `official_warning`, or `crime_definition`; clear unsupported action and state claims from warnings.
- [ ] Set `police_direct_trade_001` and `police_shopping_mall_001` to `published_at: null` with `retrieved_at: "2026-08-27"`.
- [ ] Run case-profile and catalog validation tests to green.

### Task 6: Fill the eight evidence-backed coverage gaps

**Files:**
- Modify: `backend/data/cases/fraud_taxonomy.json` only if an existing field cannot represent a sourced case
- Modify: active `backend/data/cases/official_cases_*.json`
- Modify: `backend/tests/test_case_catalog_validation.py`
- Modify: `docs/data/current-case-source-audit.md`

**Coverage tags:** `money_mule_recruitment`, `rental_listing`, `illegal_lending`, `recovery_scam`, `business_invoice`, `deepfake_impersonation`, `sim_or_mobile_payment`, `romance_scam`.

- [ ] Write a failing test that requires one verified active case per coverage tag.
- [ ] Verify it fails because those tags are absent.
- [ ] Search only police/ECRM, KISA/보호나라, 금융위/금감원, and other government sources; add a case only after three direct observable elements are verified.
- [ ] Store exact URL, evidence summary, date or retrieval date, profile, and coverage tag for each accepted case.
- [ ] If an area lacks a qualifying official primary source, record the official search failure in the audit instead of inventing a case.
- [ ] Run catalog and coverage tests to green.

### Task 7: Full audit and regression verification

**Files:**
- Modify: `docs/data/current-case-source-audit.md`
- Modify: `README.md` only if it states the catalog count or guarantees.

- [ ] Add a final real-catalog validator regression test.
- [ ] Run `cd backend && python -m scripts.validate_case_catalog`.
- [ ] Run `cd backend && pytest -q`.
- [ ] Run `git diff --check` and inspect `git status --short`.
- [ ] Commit only catalog, quarantine, validation, test, audit, and approved documentation files with message `data: clean and verify official fraud case catalog`.
