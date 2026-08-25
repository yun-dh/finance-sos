# 사례 단위 유사 사기 사례 검색 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 문서 정의가 아니라 공식 자료 기반의 구체적인 사기 수법·사례 레코드를 검색하고, 사용자 상황과 일치하는 특징을 화면에 보여준다.

**Architecture:** 기존 출처 문단 검색을 사례 레코드 검색으로 교체한다. 각 사례는 채널, 사칭 대상, 유인 방식, 요구 행동, 사용자 행동 등의 구조화된 특징을 가지며, 검색은 TF-IDF 문자 유사도와 특징 겹침 점수를 결합한다. API는 사례 ID, 사건 흐름, 유사 이유를 프론트에 전달하고 대응 방안은 기존 별도 섹션에 유지한다.

**Tech Stack:** FastAPI, Pydantic, scikit-learn TF-IDF/cosine similarity, Next.js, TypeScript, JSON knowledge fixtures, pytest.

## Global Constraints

- 유사 사례 카드는 공식 출처 기반 사례만 표시한다.
- 사례 카드에는 신고·지급정지·비밀번호 변경 등의 대응 문장을 넣지 않는다.
- 검색 결과가 없거나 유사도가 낮으면 임의로 일치 사례라고 단정하지 않는다.
- 새 외부 API나 유료 LLM 의존성은 추가하지 않는다.

---

### Task 1: 사례 레코드 스키마와 데이터 추가

**Files:**
- Create: `backend/data/cases/*.json`
- Modify: `backend/tests/test_retrieval.py`

**Interfaces:**
- 사례 JSON은 `case_id`, `title`, `case_summary`, `flow`, `features`, `source_url`, `institution`, `published_at`, `source_type`을 제공한다.
- `features`는 검색 특징과 UI의 “유사한 이유” 칩에 함께 사용한다.

- [ ] **Step 1: Write the failing test**

```python
def test_case_fixture_contains_structured_flow_and_features() -> None:
    cases = load_case_records()

    assert cases
    assert all(case.case_id and case.case_summary for case in cases)
    assert all(case.flow and case.features for case in cases)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest -q backend/tests/test_retrieval.py -k structured_flow`

Expected: FAIL because the case loader and case records do not exist yet.

- [ ] **Step 3: Add case-level official fixtures**

Create records for delivery-message smishing, QR quishing, official-document malicious-app abuse, safety-account voice phishing, loan/fee impersonation, family impersonation, direct-trade fraud, and shopping-mall fraud. Each record keeps the official source URL and uses only details supported by the source material.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest -q backend/tests/test_retrieval.py -k structured_flow`

Expected: PASS.

---

### Task 2: 사례 단위 하이브리드 검색 구현

**Files:**
- Modify: `backend/app/services/retrieval.py`
- Modify: `backend/tests/test_retrieval.py`

**Interfaces:**
- `CaseRetriever.search(request: AnalyzeRequest, top_k: int = 3) -> list[CaseResult]`
- `CaseResult` exposes `case_id`, `title`, `description`, `flow`, `matched_features`, `source_url`, `institution`, `published_at`, `source_type`, and `similarity`.

- [ ] **Step 1: Write the failing tests**

```python
def test_case_retriever_prefers_matching_channel_and_actions(tmp_path) -> None:
    write_case_fixture(tmp_path, "message_case", ["문자·메신저", "택배·배송", "링크 클릭"])
    write_case_fixture(tmp_path, "phone_case", ["전화", "금융기관", "송금"])

    results = CaseRetriever(tmp_path).search(
        AnalyzeRequest(
            situation="suspicious",
            channels=["message"],
            answers={"digital_action": ["link_clicked"]},
            ocr_text="택배 배송조회 링크를 눌렀어요.",
        ),
        top_k=1,
    )

    assert results[0].case_id == "message_case"
    assert "문자·메신저" in results[0].matched_features
    assert "링크 클릭" in results[0].matched_features
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest -q backend/tests/test_retrieval.py -k case_retriever`

Expected: FAIL because the case-level retriever and structured score do not exist.

- [ ] **Step 3: Implement minimal hybrid retrieval**

Build a query from existing answers and masked OCR, calculate lexical cosine similarity over case-only text, calculate feature overlap, and rank with a weighted combined score. Return one result per `case_id`, not one result per source URL.

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest -q backend/tests/test_retrieval.py`

Expected: PASS, including no-response-document and source-summary regression tests that remain relevant.

---

### Task 3: API 계약과 결과 화면에 구체 사례 표시

**Files:**
- Modify: `backend/app/schemas.py`
- Modify: `backend/app/services/analysis.py`
- Modify: `backend/tests/test_analysis_api.py`
- Modify: `frontend/lib/api.ts`
- Modify: `frontend/app/page.tsx`

**Interfaces:**
- `SimilarCase` adds optional `case_id`, `flow`, `matched_features`, and `source_type` fields.
- `similar_cases_for()` maps `CaseResult` into the API model.

- [ ] **Step 1: Write the failing API test**

```python
def test_analyze_returns_case_flow_and_match_reasons() -> None:
    response = client.post(
        "/api/analyze",
        json={
            "situation": "suspicious",
            "channels": ["message"],
            "answers": {"digital_action": ["link_clicked"]},
            "ocr_text": "택배 배송조회 링크를 눌렀어요.",
        },
    )

    case = response.json()["similar_cases"][0]
    assert case["case_id"]
    assert case["flow"]
    assert case["matched_features"]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest -q backend/tests/test_analysis_api.py -k case_flow`

Expected: FAIL because the response schema contains no case-level fields.

- [ ] **Step 3: Wire the new fields through the API and UI**

Render each card with title, source/date, one-line case summary, event flow, and “유사한 이유” chips. Keep the existing response action section separate and preserve the horizontal card layout.

- [ ] **Step 4: Run frontend and API tests**

Run: `pytest -q backend/tests/test_analysis_api.py` and `npm run typecheck` from `frontend`.

Expected: PASS.

---

### Task 4: 전체 검증과 문서 갱신

**Files:**
- Modify: `backend/README.md`

- [ ] **Step 1: Update retrieval documentation**

Document that `data/cases` is the source for similar-case cards, that ranking combines lexical similarity and structured feature overlap, and that response guidance remains outside the case cards.

- [ ] **Step 2: Run the complete verification suite**

Run: `pytest -q` from `backend`, `npm run typecheck && npm run build` from `frontend`, and `git diff --check` from the repository root.

Expected: all tests and the production build pass; only the existing Starlette/httpx deprecation warning may remain.
