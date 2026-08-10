# 금융 SOS `사기 당했어요` 사고 대응 고도화 Implementation Plan

> 작성일: 2026-08-10
> 기준 브랜치: `main` / `4f7b362`
> 상태: Task 0 안전 기반 완료, Task 1 착수 전
> 추적 방식: 각 단계는 `- [ ]` 체크박스로 완료 여부를 기록한다.

## Goal

현재의 `설문 → 규칙 분석 → 유사 사례·대응 안내` 흐름을 다음의 실제 금융피해 사고 대응 흐름으로 발전시킨다.

```text
사기 당했어요
  → 긴급 트리아지
  → 분석을 기다리지 않는 즉시 행동
  → 상황별 증거 수집
  → 마스킹된 구조화 정보 추출
  → 사용자 확인·수정
  → 사건 타임라인 재구성
  → 보유·누락 증거 체크리스트
  → 신고 준비팩과 공식기관 연결
```

최종 제품 정의는 다음과 같다.

> 금융 SOS의 `사기 당했어요`는 사기 여부를 판결하는 기능이 아니라, 피해 직후 행동 순서를 결정하고 흩어진 자료를 신고 준비가 가능한 사건 정보로 구조화하는 사고 대응 도구다.

## Current Baseline

현재 `main`에 존재하는 기능은 유지·재사용한다.

- `suspicious`와 `victimized` 진입 흐름
- 공통·조건부 질문과 복수 선택 답변
- JPG·PNG 최대 5장, 파일당 10MB의 메모리 전용 업로드
- `OCRService` 기반 PaddleOCR
- `mask_sensitive_data()` 기반 개인정보 마스킹
- `urgent`, `caution`, `unclear` 규칙 기반 위험도
- `CaseRetriever` 기반 공식 사례 검색
- `KnowledgeRetriever` 기반 행동별 공식 대응 근거 검색
- 공식 지식 카탈로그 30개 문서·69개 청크·13개 통제 주제
- 1394·112·1332·118 역할 분리
- 백엔드 79개 테스트와 프론트 typecheck·production build 기준

현재 빠진 핵심 기능은 다음과 같다.

- 업로드 전 긴급 트리아지
- 사고 유형별 자료 요청
- 문서별 추출 정보와 출처 연결
- 사건 타임라인
- 보유·누락 증거 체크리스트
- 사용자 확인·수정
- 신고 준비용 사건 요약
- 출력·내보내기가 가능한 증거팩

## Architecture Decision

### 기존 책임은 그대로 유지한다

- OCR 실행: `backend/app/services/ocr.py::OCRService`
- 개인정보 마스킹: `mask_sensitive_data()`
- 위험도·신호·행동 조합: `backend/app/services/analysis.py::analyze_case()`
- 유사 사례: `CaseRetriever`
- 공식 대응 근거: `KnowledgeRetriever`
- 요청·응답 계약: `backend/app/schemas.py`
- 프론트 요청: `frontend/lib/api.ts::requestAnalysis()`
- 프론트 단계 상태: `frontend/app/page.tsx`

### 새 책임이 필요한 지점

사건의 사실·타임라인·증거 상태를 조합하는 책임은 현재 모듈에 없다. 이 기능은 위험도나 검색을 복제하지 않는 독립 책임이므로 다음 모듈 하나만 새로 추가한다.

```text
backend/app/services/incident.py
  - 마스킹된 OCR 문서와 사용자 답변을 구조화한다.
  - 사실과 출처를 연결한다.
  - 확인 가능한 사건 타임라인을 만든다.
  - 보유·누락 증거와 추가 질문을 만든다.
  - 위험도, 공식 대응 순서, 사례 검색은 결정하지 않는다.
```

별도의 `rag.py`, `ocr_new.py`, `risk_service.py`, `vector_search.py`, 중복 분석 endpoint는 만들지 않는다.

## Target User Flow

### 1. 긴급 트리아지

`사기 당했어요` 선택 직후 자료 업로드 화면으로 이동하지 않는다. 다음 질문을 먼저 보여준다.

1. 돈이 빠져나갔거나 결제되었는가?
2. 언제 발생했는가?
3. 어떤 수단인가? 계좌이체·카드·현금·상품권·가상자산
4. 인증번호·비밀번호·신분증·카드정보를 전달했는가?
5. 앱 설치·권한 허용·원격제어가 있었는가?
6. 현금 전달·협박·대면 유도처럼 즉각적인 신체 위험이 있는가?

### 2. 즉시 행동

규칙에 해당하면 백엔드 분석이나 OCR을 기다리지 않고 행동 카드를 표시한다.

| 조건 | 즉시 행동 |
| --- | --- |
| 송금·계좌이체 직후 | 1394와 거래 금융회사 공식 고객센터 확인 |
| 카드·간편결제 | 카드사 공식 고객센터와 승인·결제 내역 확인 |
| 인증정보 노출 | 금융회사에 인증수단 이용정지·재발급 문의 |
| 악성 앱·원격제어 | 해당 기기에서 금융업무 중단, 118·금융회사 확인 |
| 현금 전달·협박·대면 위험 | 112 긴급 신고 |

즉시 행동을 확인한 뒤 사용자가 `자료 정리 계속하기`를 선택하면 증거 입력으로 이동한다.

### 3. 상황별 증거 입력

트리아지 결과에 따라 첫 업로드 문구와 권장 자료를 다르게 표시한다.

- 계좌이체: 이체 완료 화면 또는 거래내역
- 카드 결제: 승인 내역 또는 카드사 알림
- 온라인 거래: 판매 게시물·판매자 프로필·대화·송금 내역
- 개인정보 노출: 정보를 요구한 메시지 또는 입력 화면
- 악성 앱: 설치 요구 메시지·앱 이름·권한 화면
- 전화 피해: 통화기록·발신번호·통화 시각

자료는 선택 사항이며 자료가 없어도 질문으로 진행한다.

### 4. 사건 검토와 신고 준비팩

결과 화면은 다음 순서로 구성한다.

1. 지금 해야 할 행동
2. 사용자가 확인한 사건 요약
3. 확인된 사실과 출처
4. 사건 타임라인
5. 보유 중인 증거
6. 추가로 준비하면 좋은 증거
7. 확인이 필요한 질문
8. 공식기관별 대응 경로와 근거
9. 인쇄·PDF 저장용 신고 준비팩

## Target Data Contract

기존 응답 필드는 유지하고 `victimized` 결과에만 `incident_pack`을 추가한다.

```python
class OCRDocument(BaseModel):
    document_id: str
    filename: str
    evidence_type: Literal[
        "transfer_receipt",
        "payment_record",
        "conversation",
        "call_record",
        "listing_or_profile",
        "app_screen",
        "other",
    ] = "other"
    text: str


class IncidentFact(BaseModel):
    fact_id: str
    kind: Literal[
        "amount",
        "occurred_at",
        "financial_company",
        "payment_method",
        "counterparty_account",
        "counterparty_phone",
        "url",
        "app_name",
        "contact_channel",
        "requested_action",
    ]
    display_value: str
    source_refs: list[str]
    status: Literal["extracted", "user_confirmed", "needs_review"]


class TimelineEvent(BaseModel):
    event_id: str
    occurred_at: str | None
    time_precision: Literal["exact", "date_only", "relative", "unknown"]
    title: str
    description: str
    source_refs: list[str]
    status: Literal["confirmed", "needs_review"]


class EvidenceItem(BaseModel):
    evidence_id: str
    label: str
    status: Literal["available", "missing", "not_applicable", "needs_review"]
    source_refs: list[str]
    next_step: str | None = None


class IncidentPack(BaseModel):
    summary: str
    facts: list[IncidentFact]
    timeline: list[TimelineEvent]
    evidence: list[EvidenceItem]
    missing_questions: list[str]
    confirmed_count: int
    review_count: int
```

`AnalyzeResponse`는 다음처럼 확장한다.

```python
incident_pack: IncidentPack | None = None
```

정밀한 것처럼 보이는 `사기 확률`, `증거 신뢰도 92%`, `신고 준비도 83%` 같은 숫자는 만들지 않는다. 대신 `확인 완료 5개 / 확인 필요 2개`처럼 실제 상태 개수를 보여준다.

## Global Constraints

- 사기 여부를 확정하지 않는다.
- 신고·지급정지·환급을 자동 실행하지 않는다.
- 위험도와 즉시 행동 순서는 규칙 기반으로 유지한다.
- 검색 결과가 없으면 안전 판정이 아니라 `판단 어려움`으로 처리한다.
- 근거가 부족한 구체적 사기 사례를 추정해서 표시하지 않는다.
- 날짜·금액·기관명·사건을 자료 없이 임의로 채우지 않는다.
- 원본 이미지는 요청 메모리에서만 처리하고 저장하지 않는다.
- API·로그·향후 LLM에는 마스킹된 값만 전달한다.
- 계좌·전화번호는 전체 값을 재노출하지 않고 뒤 4자리 등 최소 식별 정보만 표시한다.
- 사용자가 모든 추출값을 확인·수정·`모르겠어요` 처리할 수 있어야 한다.
- 현재 공식 지식 카탈로그와 retriever를 재사용한다.
- 새 기능을 완료로 문서화하기 전에 회귀 테스트와 실제 브라우저 검증을 통과한다.

## Out of Scope

이번 MVP 계획에는 다음을 포함하지 않는다.

- 은행·카드사·경찰 API를 통한 자동 지급정지 또는 자동 신고
- 사용자 계정과 사건 영구 저장
- 원본 증거의 서버 보관
- 음성 파일 STT
- APK 정적·동적 분석
- 법률 판단·환급 가능성·승소 가능성 예측
- 블록체인 거래 추적
- 실시간 웹 검색과 자동 크롤링

---

## Task 0: Baseline, Branch, Existing P0 Gate

**Files:**
- Read: `README.md`
- Read: `backend/README.md`
- Read: `docs/TEAM_HANDOFF.md`
- Test: existing backend and frontend suites

- [x] **Step 1: 작업 브랜치와 상태 확인**

```bash
git status --short --branch
git rev-parse HEAD
```

새 브랜치가 필요하면 `codex/feat-victimized-incident-response`를 사용한다.

- [x] **Step 2: 현재 기준 검증**

```bash
cd backend
PYTHONPATH=. python scripts/validate_knowledge_catalog.py
python -m pytest -q

cd ../frontend
npm run typecheck
npm run build
```

Expected:

- 카탈로그 30개 문서·69개 청크
- 백엔드 79 passed와 기존 경고 1개
- 프론트 typecheck와 build 성공

- [x] **Step 3: 기존 P0를 구현 선행 조건으로 고정**

다음 네 항목을 완료하거나 같은 브랜치에서 먼저 처리한다.

1. `trade_status` 위험도 매핑과 frontend fallback 일치
2. 실제 `AnalyzeRequest → build_guidance_query() → /api/analyze` 평가
3. JSON·multipart 요청 15초 timeout과 pending 해제
4. 공식기관 exact host allowlist

- [x] **Step 4: 새로 확인된 안전 게이트를 테스트로 고정**

- 날짜 `2026-08-09`가 계좌번호로 마스킹되지 않는다.
- 하이픈·공백이 없는 계좌번호도 안전하게 마스킹된다.
- `송금` 하나만으로 대출·기관 사칭 같은 구체 사례를 추천하지 않는다.
- 조건부 질문이 사라지면 이전 답변도 분석 요청에서 제거된다.

**2026-08-10 실행 결과:**

- 작업 브랜치: `codex/feat-victimized-incident-response`
- 카탈로그: 30개 문서·69개 청크·13개 주제 검증 통과
- 백엔드: 102 passed, 기존 Starlette/httpx 경고 1개
- 프론트엔드: Node 테스트 6 passed, typecheck·production build 통과
- production-query 평가: Top-1 30/30, Top-3 30/30, 안전 주제 불일치 0건
- 실제 브라우저: 온라인 거래 `대금 송금`이 `urgent`와 온라인 거래 피해 신호로 표시됨
- 추가 개선: 긴급 온라인 거래의 행동 순서를 금융회사 확인 → 거래 자료 보관 → 경찰 신고로 정렬

---

## Task 1: 개인정보 마스킹과 문서 출처 계약 보강

**Files:**
- Modify: `backend/app/services/ocr.py`
- Modify: `backend/app/schemas.py`
- Modify: `backend/app/main.py`
- Modify: `backend/tests/test_ocr_api.py`
- Test: `backend/tests/test_analysis_api.py`

**Interfaces:**
- Consumes: 파일별 OCR 결과와 사용자가 선택한 증거 유형
- Produces: 마스킹된 `OCRDocument[]`와 안정적인 `document_id`

- [ ] **Step 1: 날짜 오인과 구분자 없는 계좌번호 회귀 테스트 작성**
- [ ] **Step 2: 전화번호·계좌번호를 전체 삭제하지 않고 안전한 표시값으로 변환하는 내부 규칙 결정**
- [ ] **Step 3: `OCRDocument`에 `document_id`와 `evidence_type` 추가**
- [ ] **Step 4: `/api/analyze-with-attachments`가 문서별 OCR 결과를 유지하도록 변경**
- [ ] **Step 5: 원본·마스킹 전 텍스트가 예외와 로그에 포함되지 않는지 테스트**

Acceptance criteria:

- 날짜·시각·금액은 사건 재구성에 사용할 수 있다.
- 계좌·전화·카드·주민등록번호·이메일은 응답과 로그에서 안전하게 가려진다.
- 같은 파일의 추출 사실이 해당 `document_id`를 출처로 가진다.
- 기존 `/api/ocr`와 `/api/analyze-with-attachments` 계약의 하위 호환이 유지된다.

Suggested commit:

```text
fix: preserve incident dates while masking identifiers
```

---

## Task 2: 업로드 전 긴급 트리아지 화면

**Files:**
- Modify: `frontend/app/page.tsx`
- Modify: `frontend/lib/api.ts`
- Modify: `backend/app/schemas.py` only if a typed triage object is required
- Test: `backend/tests/test_analysis_api.py`
- Add: frontend browser-flow test or documented browser verification fixture

**Interfaces:**
- Consumes: 기존 `Answers`의 `financial_loss`, `transaction_timing`, `exposed_info`, `app_action`, `device_status`
- Produces: 즉시 행동 카드와 미리 채워진 분석 답변

- [ ] **Step 1: `victimized` 선택 시 `upload`이 아니라 `victim_triage`로 이동하는 실패 테스트 작성**
- [ ] **Step 2: 송금·결제·정보 노출·기기 침해·신체 위험 질문 구현**
- [ ] **Step 3: 송금 직후·인증정보 노출·기기 침해·신체 위험에 대한 규칙 기반 즉시 행동 구현**
- [ ] **Step 4: 즉시 행동 카드에 전화 CTA와 `자료 정리 계속하기` 버튼 제공**
- [ ] **Step 5: 트리아지에서 답한 질문을 이후 공통 질문에서 다시 묻지 않도록 질문 목록 정규화**
- [ ] **Step 6: 조건이 사라진 질문의 오래된 답변을 제거**

Acceptance criteria:

- 피해 사용자는 업로드 전에 송금 여부와 피해 시점을 답한다.
- 송금·결제·민감정보·원격제어 상황은 백엔드를 기다리지 않고 행동 카드를 본다.
- 이미 답한 질문을 반복하지 않는다.
- 트리아지 답변은 기존 `AnalyzeRequest.answers`에 전달되어 백엔드 규칙과 검색에 재사용된다.
- 375px 모바일에서 긴급 행동 카드가 세로 배치되고 가로 오버플로가 없다.

Suggested commit:

```text
feat: add victim emergency triage before evidence intake
```

---

## Task 3: 사고 유형별 증거 입력

**Files:**
- Modify: `frontend/app/page.tsx`
- Modify: `frontend/lib/api.ts`
- Modify: `backend/app/schemas.py`
- Modify: `backend/app/main.py`
- Test: `backend/tests/test_ocr_api.py`

- [ ] **Step 1: 트리아지 결과별 권장 자료 매핑 정의**
- [ ] **Step 2: 각 파일에 증거 유형을 선택할 수 있는 UI 제공**
- [ ] **Step 3: multipart payload에 파일 순서와 `evidence_type` 메타데이터 포함**
- [ ] **Step 4: 백엔드가 파일과 메타데이터 개수·순서를 검증**
- [ ] **Step 5: 자료가 없는 사용자의 텍스트·질문 경로 유지**

Acceptance criteria:

- 사용자는 파일마다 이체내역·대화·통화기록·판매 게시물·앱 화면·기타를 구분할 수 있다.
- 메타데이터와 파일 수가 다르면 422를 반환한다.
- 최대 5장·파일당 10MB·JPG/PNG 제한을 유지한다.
- 파일이 없어도 분석을 완료할 수 있다.

Suggested commit:

```text
feat: collect typed evidence for victim incidents
```

---

## Task 4: 사건 사실 추출과 사용자 확인 계약

**Files:**
- Create: `backend/app/services/incident.py`
- Modify: `backend/app/schemas.py`
- Modify: `backend/app/services/analysis.py`
- Add: `backend/tests/test_incident.py`
- Modify: `backend/tests/test_analysis_api.py`

**Interfaces:**
- Consumes: `AnalyzeRequest`, 마스킹된 `OCRDocument[]`
- Produces: `IncidentFact[]`, `missing_questions[]`

- [ ] **Step 1: 금액·날짜·시각·금융회사·결제수단·부분 마스킹 식별자 추출 테스트 작성**
- [ ] **Step 2: 모든 사실에 `source_refs`와 `status`가 존재하도록 테스트**
- [ ] **Step 3: `incident.py`에 결정적 파서와 사실 병합 규칙 구현**
- [ ] **Step 4: 서로 충돌하는 금액·시각은 하나를 임의 선택하지 않고 `needs_review` 처리**
- [ ] **Step 5: 사용자가 수정한 값을 재요청할 수 있도록 `fact_corrections` 요청 필드 추가**
- [ ] **Step 6: 수정값도 원본 민감정보가 아닌 마스킹된 표시값만 받도록 검증**

Acceptance criteria:

- OCR·추가 정보·답변에서 나온 사실은 출처를 추적할 수 있다.
- 확인되지 않은 정보는 추정으로 채우지 않는다.
- 충돌 값은 사용자 검토 대상으로 남는다.
- `suspicious` 응답은 `incident_pack=None`으로 기존 동작을 유지한다.
- `victimized` 응답은 구조화된 사실과 확인 질문을 반환한다.

Suggested commit:

```text
feat: extract source-backed victim incident facts
```

---

## Task 5: 사건 타임라인 재구성

**Files:**
- Modify: `backend/app/services/incident.py`
- Modify: `backend/app/schemas.py`
- Modify: `backend/tests/test_incident.py`
- Modify: `backend/tests/test_analysis_api.py`

- [ ] **Step 1: 정확한 시각·날짜만 있는 시각·상대 시점·시각 불명 이벤트의 정렬 테스트 작성**
- [ ] **Step 2: 메시지 수신·통화·링크 실행·앱 설치·송금·추가 요구 이벤트 규칙 정의**
- [ ] **Step 3: 같은 사실을 중복 이벤트로 만들지 않는 병합 규칙 구현**
- [ ] **Step 4: 근거 없는 발생 시각을 생성하지 않도록 테스트**
- [ ] **Step 5: 사건 순서를 바꾸는 사용자 수정값 반영**

Acceptance criteria:

- 이벤트는 확인 가능한 시각순으로 정렬된다.
- 시각이 없는 이벤트는 `시각 확인 필요`로 별도 표시된다.
- 각 이벤트에 하나 이상의 출처가 있다.
- 업로드 순서가 사건 순서로 오인되지 않는다.
- 날짜가 계좌번호로 마스킹되는 회귀가 없다.

Suggested commit:

```text
feat: reconstruct source-backed incident timelines
```

---

## Task 6: 증거 체크리스트와 누락 질문

**Files:**
- Modify: `backend/app/services/incident.py`
- Modify: `backend/app/schemas.py`
- Modify: `backend/app/services/analysis.py`
- Modify: `backend/tests/test_incident.py`
- Modify: `backend/tests/test_analysis_api.py`

- [ ] **Step 1: 피해 유형별 필요한 증거 매트릭스 작성**

최소 매트릭스:

| 피해 유형 | 우선 증거 |
| --- | --- |
| 계좌이체 | 이체내역, 상대 계좌 표시 자료, 대화, 상대 연락처·프로필 |
| 카드·간편결제 | 승인 내역, 카드사 알림, 주문·결제 화면, 상대와의 대화 |
| 온라인 거래 | 게시물, 판매자 프로필, 대화, 송금 내역, 배송 상태 |
| 개인정보 노출 | 요구 메시지, 입력한 항목 종류, 노출 시점, 관련 URL |
| 앱·원격제어 | 설치 요구 메시지, 앱 이름, 권한 화면, 기기 이상 상태 |

- [ ] **Step 2: 업로드 유형과 추출 사실을 사용해 `available` 상태 판정**
- [ ] **Step 3: 없는 증거를 `missing`으로 만들고 구체적 확보 방법 제공**
- [ ] **Step 4: 사건에 해당하지 않는 항목을 `not_applicable`로 분리**
- [ ] **Step 5: 결과를 바꿀 수 있는 누락 정보만 `missing_questions`로 생성**

Acceptance criteria:

- 체크리스트는 모든 사용자에게 동일한 목록을 강요하지 않는다.
- 보유 증거에는 실제 `source_refs`가 연결된다.
- 누락 증거는 왜 필요한지와 다음 행동을 설명한다.
- 존재하지 않는 증거를 확보된 것으로 표시하지 않는다.
- 질문 수는 사건 유형별로 최소화한다.

Suggested commit:

```text
feat: build victim evidence readiness checklists
```

---

## Task 7: 신고 준비팩 결과 UI와 사용자 수정

**Files:**
- Modify: `frontend/lib/api.ts`
- Modify: `frontend/app/page.tsx`
- Optional Create: `frontend/components/IncidentFactReview.tsx`
- Optional Create: `frontend/components/IncidentTimeline.tsx`
- Optional Create: `frontend/components/EvidenceChecklist.tsx`
- Optional Create: `frontend/components/IncidentPack.tsx`

`page.tsx`가 현재 약 2,000줄이므로 결과 UI를 추가할 때는 위 네 컴포넌트로 책임을 분리한다. 이 컴포넌트들은 API 호출이나 위험도 결정을 직접 하지 않는다.

- [ ] **Step 1: `AnalysisResult`에 `incident_pack` 타입 추가**
- [ ] **Step 2: 사실 확인·수정·모르겠어요 UI 구현**
- [ ] **Step 3: 수정 제출 중 pending·timeout·실패 fallback 구현**
- [ ] **Step 4: 타임라인과 각 이벤트의 증거 출처 표시**
- [ ] **Step 5: 보유·누락·해당 없음 증거를 분리 표시**
- [ ] **Step 6: 확인 완료·확인 필요 개수 표시**
- [ ] **Step 7: 공식 대응 카드와 사례 카드를 사건팩과 시각적으로 분리**
- [ ] **Step 8: 사례 근거가 부족하면 구체 사례 대신 추가 정보 필요 상태 표시**

Acceptance criteria:

- 사용자가 AI/OCR 추출값과 본인이 확인한 값을 구분할 수 있다.
- `모르겠어요`가 정상 선택지로 작동한다.
- 화면에서 수정한 값이 신고 준비팩에 반영된다.
- 근거 없는 유사 사례 fallback을 표시하지 않는다.
- 375px, 768px, 1280px에서 가로 페이지 오버플로가 없다.
- 키보드로 파일 선택·사실 수정·CTA 접근이 가능하다.

Suggested commit:

```text
feat: add editable victim incident response pack
```

---

## Task 8: 인쇄·PDF 저장 가능한 준비팩

**Files:**
- Modify: `frontend/app/page.tsx` or `frontend/components/IncidentPack.tsx`
- Modify: `frontend/app/globals.css`

- [ ] **Step 1: 신고 준비팩 전용 인쇄 레이아웃 구현**
- [ ] **Step 2: `window.print()` 기반 `PDF로 저장` 버튼 제공**
- [ ] **Step 3: 긴급 CTA·입력 버튼·가로 스크롤 카드는 인쇄에서 제외**
- [ ] **Step 4: 사건 요약·사실·타임라인·증거 목록·면책 문구·공식 출처 포함**
- [ ] **Step 5: 전체 계좌·전화·주민등록번호가 인쇄 결과에 노출되지 않는지 검증**

Acceptance criteria:

- 서버에 파일을 저장하지 않고 브라우저에서 인쇄·PDF 저장할 수 있다.
- A4 기준으로 내용이 잘리지 않는다.
- 모든 민감 식별자는 마스킹된 상태다.
- `공식 신고서가 아닌 신고 전 준비자료`라는 문구가 포함된다.

Suggested commit:

```text
feat: add printable victim incident packs
```

---

## Task 9: 선택적 생성형 AI 요약

이 단계는 Task 1~8의 결정적 사건팩이 안정된 뒤에만 진행한다.

**Files:**
- Modify: `backend/app/services/incident.py`
- Modify: `backend/app/services/analysis.py`
- Modify: `backend/app/schemas.py`
- Modify: `backend/requirements.txt` only when a provider SDK is actually selected
- Add: masked prompt and fallback tests

허용 역할:

- 사용자가 확인한 사실의 자연어 사건 요약
- 확인이 필요한 사실을 묻는 짧은 질문 후보
- 기관에 설명할 진술서 초안

금지 역할:

- 위험도 결정
- 사기 확정
- 지급정지·신고 우선순위 결정
- 존재하지 않는 날짜·금액·기관·사건 생성
- 원본 이미지·마스킹 전 개인정보 전송

- [ ] **Step 1: 기능 플래그와 키 미설정 fallback 계약 작성**
- [ ] **Step 2: 마스킹된 `IncidentPack`만 입력으로 허용**
- [ ] **Step 3: 구조화 출력 스키마와 금지 표현 검증**
- [ ] **Step 4: timeout·provider 오류·잘못된 출력 시 결정적 요약으로 fallback**
- [ ] **Step 5: LLM 요약과 규칙 기반 사실이 불일치하면 규칙 기반 사실을 우선**

Acceptance criteria:

- API 키가 없어도 전체 서비스가 작동한다.
- LLM 장애가 위험도·즉시 행동·증거 체크리스트를 바꾸지 않는다.
- 원본 개인정보가 provider 요청이나 로그에 나타나지 않는다.
- 생성 문장에는 `추정`, `확인 필요` 상태가 보존된다.

Suggested commit:

```text
feat: add optional masked incident narrative generation
```

---

## Task 10: 배포·성능·브라우저 검증

**Files:**
- Modify: `backend/app/main.py`
- Modify: `frontend/.env.example`
- Modify: deployment configuration selected by the team
- Add: end-to-end verification notes or tests

- [ ] **Step 1: 배포 frontend exact origin을 환경변수 기반 CORS allowlist로 설정**
- [ ] **Step 2: `NEXT_PUBLIC_API_BASE_URL` 배포값과 HTTPS 확인**
- [ ] **Step 3: 첫 OCR 모델 다운로드·캐시와 동시 요청 동작 검증**
- [ ] **Step 4: JSON과 multipart 모두 15초 timeout·fallback 검증**
- [ ] **Step 5: 모바일·데스크톱 전체 흐름 브라우저 검증**
- [ ] **Step 6: source-link check 실행 및 실패 링크 분리**

필수 E2E 시나리오:

1. 10분 전 계좌이체 피해 → 즉시 1394·금융회사 → 이체·대화 자료 → 타임라인·증거팩
2. 카드 결제 피해 → 카드사 안내 → 승인 내역 중심 증거팩
3. 개인정보와 인증번호 노출 → 인증수단 대응 → 노출 항목 체크리스트
4. 악성 앱·원격제어 → 기기 사용 중단 안내 → 118·금융회사
5. 중고거래 송금·미배송·연락 두절 → `urgent` → 거래 게시물·대화·송금 증거
6. 정보 부족 → `unclear` → 구체 사기 유형 단정 없이 추가 질문
7. 백엔드 중단 → 15초 안에 안전 fallback 결과

Acceptance criteria:

- 실제 배포 URL에서 프론트와 백엔드 요청이 성공한다.
- 긴급 행동은 OCR·LLM보다 먼저 표시된다.
- 원본 이미지와 마스킹 전 OCR이 서버 파일·로그에 남지 않는다.
- 모바일에서 긴급 카드가 비정상적으로 늘어나지 않는다.
- 분석 실패 시 무한 대기가 없다.

Suggested commit:

```text
chore: verify victim flow for production deployment
```

---

## Task 11: Documentation and Handoff Update

**Files:**
- Modify: `README.md`
- Modify: `backend/README.md`
- Modify: `docs/TEAM_HANDOFF.md`
- Modify: `금융_SOS_페르소나_기능정의.md` only when the product contract changed

- [ ] 실제 완료된 기능만 완료 목록에 반영한다.
- [ ] 규칙 기반 위험도와 선택적 LLM 역할을 구분한다.
- [ ] 사건팩 스키마와 마스킹·비저장 경계를 문서화한다.
- [ ] 새 테스트 수치와 브라우저 검증 결과를 기록한다.
- [ ] 미완료 P0·P1을 완료로 표시하지 않는다.
- [ ] HWPX 기획서는 별도 사용자 승인 없이 스테이징하지 않는다.

Suggested commit:

```text
docs: update victim incident response handoff
```

---

## Verification Matrix

### Backend

```bash
cd backend
PYTHONPATH=. python scripts/validate_knowledge_catalog.py
python -m pytest -q tests/test_ocr_api.py
python -m pytest -q tests/test_incident.py
python -m pytest -q tests/test_analysis_api.py
python -m pytest -q tests/test_guidance_evaluation.py
python -m pytest -q
```

### Frontend

```bash
cd frontend
npm run typecheck
npm run build
```

### Repository hygiene

```bash
git diff --check
git status --short
git diff --name-only HEAD
```

커밋 대상에서 다음을 제외한다.

- `frontend/node_modules/`
- `frontend/.next/`
- `frontend/next-env.d.ts`의 자동 생성 변경
- `backend/.venv/`
- `__pycache__/`, `.pytest_cache/`
- 사용자 HWPX·스크린샷·증거 자료

## Release Gates

### Gate A — Safety MVP

- 업로드 전 긴급 트리아지
- 규칙 기반 즉시 행동
- 기존 네 P0 해결
- 개인정보 마스킹 회귀 해결
- 근거 부족 사례 추천 차단
- 무한 대기 제거

### Gate B — Incident Pack MVP

- 출처가 있는 사건 사실
- 사용자 확인·수정
- 사건 타임라인
- 보유·누락 증거 체크리스트
- 인쇄 가능한 신고 준비팩

### Gate C — Competition Demo

- 선택적 생성형 AI 사건 요약 또는 명확한 AI 역할
- 7개 E2E 시나리오 통과
- 실제 HTTPS 배포 URL
- 모바일·데스크톱 검증
- 기획서의 문제·차별성·데이터·AI 역할과 실제 구현 일치

## Definition of Done

`사기 당했어요` 고도화는 다음 조건을 모두 만족해야 완료다.

- 피해 사용자가 업로드 전에 긴급 행동을 확인한다.
- 위험도와 즉시 행동이 백엔드와 frontend fallback에서 일치한다.
- 모든 추출 사실과 타임라인 이벤트에 출처 또는 `확인 필요` 상태가 있다.
- 사용자가 추출값을 수정하거나 모른다고 표시할 수 있다.
- 증거 체크리스트가 사건 유형에 따라 달라진다.
- 준비팩에 원본 개인정보가 노출되지 않는다.
- 근거가 부족한 구체 사례를 임의로 제시하지 않는다.
- 백엔드 전체 테스트와 프론트 typecheck·build가 통과한다.
- 375px 모바일과 데스크톱에서 핵심 흐름이 정상 작동한다.
- 분석·OCR·선택적 LLM 장애 시 15초 안에 안전 fallback으로 종료한다.
- 실제 배포 URL에서 전체 시나리오를 완료할 수 있다.
