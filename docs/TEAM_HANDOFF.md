# 금융 SOS 팀 인수인계

> 기준일: 2026-08-26
>
> 이 문서는 팀원과 Codex가 작업을 시작할 때 먼저 읽는 단일 기준 문서다. 아래의 완료 항목과 P0 항목을 구분해서 읽는다.

## 1. 지금 먼저 확인할 것

### 빠른 현황

- `main`은 GitHub에 push되어 있다.
- 기능 병합 기준은 `e566844 merge: integrate official guidance expansion`이다.
- 문서 정리 시작점은 `1f9e05c`다.
- 백엔드 최신 검증 기준은 **122 passed**이며, 기존 Starlette/httpx 경고 1개가 있다.
- 프론트는 **10 tests**, TypeScript typecheck, production build와 데스크톱·390px 모바일 브라우저 확인을 통과했다.
- 공식 지식 카탈로그는 **30개 문서, 69개 청크, 13개 통제 주제**다.
- 기존 검색 평가 fixture 30개의 수동 query 결과는 Top-1 `96.7%`, Top-3 `100%`이며 실제 요청에서 생성한 원시 query는 Top-1 `80.0%`, Top-3 `100%`다. 별도의 실제 분석 경로 회귀 세트 16건에서는 위험도 정확도, 사례 Top-1/Top-3, 행동 출처 적중률이 모두 `100%`이고 정상 사례 오탐은 0건이다. 두 평가는 구분해서 보고하며, 16건 수치는 작은 수동 설계 표본의 회귀 결과이지 일반화 성능이 아니다.
- 아래 네 P0는 이 worktree에서 수정·검증됐다. 온라인 거래 위험도, 운영 분석 경로 평가, JSON 15초·첨부 OCR 45초 timeout, 공식 출처 exact-host 검증을 회귀 테스트가 보호한다.

### 서비스의 경계

금융 SOS는 사기를 확정하거나 신고·지급정지를 자동 실행하는 서비스가 아니다. 입력을 정리하고, 규칙 기반 위험 신호·유사한 공식 사례·공식기관의 대응 절차를 참고용으로 보여준다. 최종 판단과 신고·지급정지 여부는 거래 금융회사, 경찰, 금융감독원 등 공식기관에 확인한다.

원본 이미지는 서버에 저장하지 않고 분석 요청 중 메모리에서만 처리한다. 직접 입력하거나 OCR로 추출한 URL·전화번호는 두 상황 모두 Google Web Risk와 NAVER 검색 API Hub로 종류별 최대 3개를 보조 조회한다. `사기가 의심돼요`에서 Google 위험 일치는 긴급 신호, NAVER 사기 문맥은 주의 보조 신호로만 반영한다. `사기 당했어요`에서는 조회 카드를 보조 증거로 표시하되 피해 후 대응 우선순위를 변경하지 않는다. 실패나 결과 부재를 안전 판정으로 쓰지 않고, 자동 크롤링·LLM 설명 생성·임베딩·벡터 DB는 사용하지 않는다.

### 바로 확인할 명령

```bash
git status --short --branch
rg -n "OCRService|mask_sensitive_data|CaseRetriever|KnowledgeRetriever|build_guidance_query|analyze_case|requestAnalysis" backend frontend
```

## 2. 서비스와 사용자 흐름

사용자는 최소한의 질문과 선택 자료로 상황을 정리한다. 흐름은 다음과 같다.

```text
상황 선택
  → 연락 경로 복수 선택
  → 선택 자료·추가 정보 입력
  → 조건부 질문
  → 첨부 이미지 OCR 및 개인정보 마스킹
  → 위험 신호와 위험도 계산
  → 비슷한 공식 사례 검색
  → 행동별 공식 대응 출처와 연락처 표시
```

### 입력과 질문

1. 첫 화면에서 `사기가 의심돼요` 또는 `사기 당했어요`를 선택한다.
2. 의심 흐름에서는 문자·메신저, 전화, 이메일, 웹사이트·QR코드, 앱, SNS·온라인 거래, 기타 연락 경로를 복수로 선택한다. 피해 흐름은 연락 경로를 몰라도 자료와 피해 사실부터 입력할 수 있다.
3. 스크린샷 JPG·PNG는 최대 5장까지 선택적으로 첨부한다. URL, 발신·통화 전화번호, 앱 이름, 직접 작성한 상황 설명도 선택 입력이다. 자료가 없어도 질문만으로 진행한다.
4. 공통 질문 뒤 선택한 연락 경로에 맞는 질문을 붙인다. 금전 피해, 금융정보 노출, 요구 행동, 링크·QR·첨부파일 실행, 앱 설치·권한·원격제어, 사칭 기관, 온라인 거래 상태, 피해 시점과 추가 요구를 묻는다.
5. 답변에 따라 거래 시점, 정보 전달 방식, 기기 상태처럼 의미가 있을 때만 조건부 질문을 추가한다. 복수 선택 질문은 여러 답을 보존한다.

### 분석과 결과

- 첨부 이미지는 백엔드의 로컬 PaddleOCR로 읽고, 전화번호·계좌번호·카드번호·주민등록번호·이메일 등은 분석에 사용하기 전에 마스킹한다.
- 답변, 추가 정보, 마스킹된 OCR에서 위험 신호를 추출한다. 위험도는 `urgent`, `caution`, `unclear` 세 단계의 규칙 기반 결과다.
- `CaseRetriever`는 사용자의 수법과 비슷한 공식 사례를 찾는다. 사례 카드는 사기 확정이 아니라 수법 비교용이다.
- `KnowledgeRetriever`는 행동별 검색어와 주제를 사용해 공식 대응 절차, 증빙, 연락처 근거를 찾는다. 대응 카드는 유사 사례 카드와 분리한다.
- 결과에는 위험도, 신호, 비슷한 사례, 지금 해야 할 행동, 행동별 공식 출처와 연락처, 공식기관 확인을 요구하는 면책 문구가 포함된다.

## 3. 현재 완료된 기능

- `사기가 의심돼요`와 `사기 당했어요`의 단계형 입력·질문·결과 흐름
- 연락 경로 복수 선택과 경로별 자료 입력, 선택적 스크린샷·URL·전화번호·앱 이름·상황 설명
- 공통 질문, 연락 경로별 질문, 위험 신호에 따른 조건부 질문
- 메모리 전용 이미지 처리, 로컬 PaddleOCR, 개인정보 마스킹, 마스킹 전 국내 전화번호 후보 추출
- OCR 전화번호 후보 복수 표시·원본 대조 선택·피해 등록 상대방 전화번호 자동 입력
- 질문 답변·추가 정보·OCR을 합친 규칙 기반 위험 신호와 3단계 위험도
- `CaseRetriever` 기반 24개 사례 카탈로그 검색과 사건 흐름·매칭 특징·공식 출처 표시
- `KnowledgeRetriever` 기반 공식 대응 검색과 행동별 단계·연락처·출처 표시
- 공식 지식 카탈로그 30개 문서·69개 청크·13개 통제 주제
- 원본 이미지·분석 이력·사용자 계정·자동 크롤링·LLM·임베딩·벡터 DB가 없는 현재 프로토타입 범위. 단, 입력한 URL·전화번호의 보조 외부 조회는 지원한다.
- 백엔드 OCR·API·검색·카탈로그 테스트와 프론트 typecheck·production build
- 1394 통합 신고·상담 CTA와 112·1332·118의 역할 분리
- Google Web Risk·NAVER 검색 API Hub 보조 조회와 결과의 한계·조회 시각·출처 표시
- 구조화 사례 프로필 기반 검색, 고신뢰 일치가 없을 때 관련 없는 사례 미노출
- 위험 근거 설명, 구체적 사건 흐름, 유사한 이유, 우선순위 대응을 분리한 결과 화면

## 4. 이번 main 병합에서 변경된 사항

기능 병합 `e566844`에서 사용자에게 보이는 동작과 내부 데이터 계약은 다음처럼 확장됐다.

- `사기 당했어요` 피해 흐름을 완성하고 송금·결제·금융정보 노출·기기 침해에 대한 긴급 대응 카드를 연결했다.
- 공식 대응 자료를 자료별 원자 문서와 `guidance_chunks`로 정리하고, 엄격한 문자열·날짜·주제 검증을 적용했다.
- 공식 출처 URL, 기관, 게시일·검증일과 대응 단계가 문서별로 관리된다.
- 후보를 `action_topics`·`situations`로 좁힌 뒤 문자 단위 TF-IDF 75%와 주제 점수 25%를 결합하는 topic-aware retrieval을 적용했다.
- 30개 검색 평가 fixture와 Top-1 80% 이상·Top-3 90% 이상·안전 주제 불일치 0건이라는 평가 게이트를 추가했다.
- 행동별 출처에 `document_id`, `chunk_id`, `action_topics`를 노출해 어떤 공식 근거가 어떤 카드에 연결됐는지 확인할 수 있게 했다.
- 1394는 전기통신금융사기 통합 신고·상담 CTA로 사용하고, 112 긴급 경찰 신고, 1332 금융감독원 상담, 118 KISA 보안 상담을 분리했다.
- `README.md`와 `backend/README.md`에 카탈로그 형식, 유지보수, 실행·검증 명령을 갱신했다.

검색 평가의 Top-1 `96.7%`와 Top-3 `100%`는 fixture-authored query를 retriever에 직접 넣은 결과다. 실제 `AnalyzeRequest`에서 행동별 query를 생성해 `/api/analyze` 응답의 action source까지 검증한 결과가 아니므로 운영 품질의 최종 증거로 쓰지 않는다.

## 5. 해결된 중요 문제 — P0 회귀 기준

아래 항목은 2026-08-26 기준 모두 **FIXED / VERIFIED**다. 상세 내용은 회귀가 막아야 할 과거 문제와 acceptance criteria 기록으로 유지한다.

### P0-1. 온라인 거래 `trade_status` 위험도 매핑

- **상태:** FIXED / VERIFIED
- **현상:** `trade_status`의 `seller_off_platform`, `payment_sent`, `delivery_missing`, `seller_disappeared`가 백엔드 위험도 결정에 충분히 반영되지 않는다. 프론트의 `deriveResult()` fallback도 같은 온라인 거래 상태를 기준으로 하지 않는다.
- **영향:** 피해자가 플랫폼 밖 결제·송금 또는 미배송·연락 두절을 선택해도 `urgent` 또는 `caution`으로 우선순위가 올라가지 않아 초기 행동 안내가 늦어질 수 있다.
- **관련 파일:** `backend/app/services/analysis.py`, `backend/app/services/retrieval.py`, `frontend/app/page.tsx`, `backend/tests/test_analysis_api.py`
- **필요한 변경:** 공통 의미의 위험도 규칙을 정하고 백엔드와 프론트 fallback이 같은 매핑을 사용하게 한다. `seller_off_platform`은 `caution`, `payment_sent`·`delivery_missing`·`seller_disappeared`는 `urgent`로 처리한다.
- **Acceptance criteria:** 네 상태 각각에 대한 `/api/analyze` 계약 테스트가 존재하고 결과 위험도가 위 매핑과 일치한다. 백엔드 응답이 없을 때도 프론트 fallback이 동일한 결과를 낸다. 기존 금전 피해·민감정보·기기 침해 규칙과 회귀가 없다.

### P0-2. 운영 요청 경로의 공식 대응 query 평가

- **상태:** FIXED / VERIFIED
- **현상:** 현재 30개 fixture 평가(`backend/tests/test_guidance_evaluation.py`)는 fixture에 직접 작성한 `query`를 `KnowledgeRetriever`에 넣는다. 실제 `AnalyzeRequest`에서 `build_guidance_query()`를 만든 뒤 각 행동 카드의 출처를 반환하는 `/api/analyze` 경로를 대표 흐름별로 평가하지 않는다.
- **영향:** 보고된 Top-1 96.7%·Top-3 100%가 실제 사용자 요청의 행동별 공식 출처 라우팅 품질을 보장하지 않는다. 잘못된 대응 주제가 섞이면 안전 안내가 달라질 수 있다.
- **관련 파일:** `backend/app/services/retrieval.py`, `backend/app/services/analysis.py`, `backend/app/main.py`, `backend/tests/fixtures/guidance_retrieval_cases.json`, `backend/tests/test_guidance_evaluation.py`, `backend/tests/test_analysis_api.py`
- **필요한 변경:** `AnalyzeRequest`에서 `build_guidance_query()`로 query를 생성하는 경로를 평가 대상으로 고정하고, 송금·카드·자격증명·신분증·악성 앱·스미싱·온라인 거래·피해 증빙 등 대표 입력의 `/api/analyze` action-source 계약을 추가한다.
- **Acceptance criteria:** 생산 요청 구조로 평가했을 때 Top-1 ≥80%, Top-3 ≥90%, 안전 주제 불일치 0건을 유지한다. 대표 `/api/analyze` 응답의 각 행동 카드에 기대한 `document_id`, `chunk_id`, `action_topics`, HTTPS source URL이 존재한다. fixture-authored query 결과와 production-query 결과를 보고서에서 구분한다.

### P0-3. 분석 요청 timeout과 대기 상태 해제

- **상태:** FIXED / VERIFIED
- **현상:** `frontend/lib/api.ts`의 JSON `/api/analyze`와 multipart `/api/analyze-with-attachments` 요청에 timeout이 없다. `frontend/app/page.tsx`는 `requestAnalysis()`가 반환해야 `analysisPending`을 해제한다.
- **영향:** 백엔드가 멈추거나 OCR이 오래 걸리면 분석 화면이 무기한 대기할 수 있고, 사용자에게 안전한 기본 안내가 보이지 않을 수 있다.
- **관련 파일:** `frontend/lib/api.ts`, `frontend/app/page.tsx`, `frontend/README.md`
- **필요한 변경:** 두 요청 모두 `AbortController`를 사용하고, 일반 JSON은 15초·로컬 OCR multipart는 초기 모델 준비 시간을 고려해 45초 후 중단한다. timeout·HTTP 오류·네트워크 오류는 결정적 local fallback 경로로 보내고 모든 분기에서 `analysisPending`을 해제한다.
- **Acceptance criteria:** JSON 요청은 15초, multipart 요청은 45초에 중단된다. timeout 뒤 결과 화면으로 이동하고 기존 fallback이 표시된다. 성공·HTTP 오류·네트워크 오류·abort에 대해 pending 상태가 반드시 false가 된다.

### P0-4. 공식 출처 URL의 정확한 호스트 검증

- **상태:** FIXED / VERIFIED
- **현상:** `backend/app/services/knowledge_catalog.py`의 현재 검증은 URL이 HTTPS인지와 형식 일부만 확인한다. 검토된 공식기관의 정확한 호스트 허용 목록과 URL 자격증명 차단이 없다.
- **영향:** 공식기관처럼 보이는 위장 URL이 카탈로그에 들어가면 대응 카드가 신뢰할 수 없는 출처로 연결될 수 있다.
- **관련 파일:** `backend/app/services/knowledge_catalog.py`, `backend/data/knowledge/*.json`, `backend/tests/test_knowledge_catalog.py`
- **필요한 변경:** 검토된 정확한 호스트만 허용하는 목록을 둔다. 현재 카탈로그에서 검토 대상인 `www.fsc.go.kr`, `fsc.go.kr`, `www.police.go.kr`, `police.go.kr`, `ecrm.police.go.kr`, `www.kisa.or.kr`, `kisa.or.kr`, `www.kca.go.kr`, `kca.go.kr`, `www.consumer.go.kr`, `consumer.go.kr`, `msafer.or.kr`, `www.msafer.or.kr`, `kidc.eprivacy.go.kr`, `eprivacy.go.kr`, `payinfo.or.kr`, `www.payinfo.or.kr`, `gongsi.crefia.or.kr`, `customer.crefia.or.kr`, `rrncc.go.kr`를 실제 검토 후 명시적으로 관리한다. 서브도메인 suffix 일치로 대체하지 않는다.
- **Acceptance criteria:** HTTPS가 아닌 URL, URL 사용자정보가 있는 URL, `fsc.go.kr.evil.example` 같은 deceptive suffix host, 허용 목록 밖 host가 validator와 테스트에서 거부된다. 현재 30개 문서의 검증된 출처는 모두 exact allowlist를 통과하고, source URL을 저장·표시하는 기존 계약은 유지된다.

## 6. 시스템 구조와 데이터 흐름

### 책임 경계

```text
frontend/app/page.tsx
  → frontend/lib/api.ts::requestAnalysis()
  → /api/analyze 또는 /api/analyze-with-attachments
  → backend/app/main.py
  → OCRService.extract_text()        # 첨부가 있을 때만
  → extract_url_candidates()         # 마스킹 전 URL 정규화·중복 제거
  → extract_phone_candidates()       # 마스킹 전 국내 전화번호 정규화
  → mask_sensitive_data()
  → AnalyzeRequest.ocr_text
  → analyze_case()
       ├─ ocr_signals()              # 위험 신호
       ├─ CaseRetriever.search()     # 비슷한 사례
       ├─ build_guidance_query()
       ├─ guidance_topics_for()
       └─ KnowledgeRetriever.search()# 공식 대응 근거
  → AnalyzeResponse
  → 결과 화면
```

- 원본 이미지는 업로드 요청 안에서만 메모리에 머문다. OCR 결과는 마스킹된 뒤 규칙과 검색에 전달된다.
- `CaseRetriever`는 `backend/data/cases/`의 공식 사례와 수법·사건 흐름을 검색한다.
- `KnowledgeRetriever`는 `backend/data/knowledge/`의 공식 문서 청크에서 대응 절차의 근거를 검색한다.
- `analyze_case()`가 위험도, 신호, 유사 사례, 행동 카드, 행동별 출처를 조합한다.
- 현재 로컬 검색은 문자 단위 TF-IDF와 구조화된 특징·주제 메타데이터를 사용한다. live web search, embeddings, vector DB, LLM은 이 흐름에 없다.

## 7. 반드시 재사용할 모듈

| 목적 | 기존 진입점 | 재사용 규칙 |
| --- | --- | --- |
| 이미지 OCR | `backend/app/services/ocr.py`의 `OCRService` | 새 OCR 초기화나 `ocr_new.py`를 만들지 말고 기존 서비스에 확장한다. |
| 개인정보 마스킹 | `mask_sensitive_data()` | OCR·검색어·LLM 후보 입력·로그에 같은 마스킹 함수를 적용한다. |
| 유사 사례 검색 | `CaseRetriever` | 별도 similarity service나 두 번째 사례 검색기를 만들지 않는다. |
| 공식 대응 검색 | `KnowledgeRetriever` | 공식 문서 검색은 기존 catalog와 retriever를 확장한다. |
| 사례 검색어 | `build_retrieval_query()` | 답변·추가 정보·OCR을 합치는 규칙은 이 함수에 둔다. |
| 대응 검색어 | `build_guidance_query()` | 행동별 공식 대응 query 생성은 이 함수에 둔다. |
| 주제 매핑 | `guidance_topics_for()` | 답변·OCR·상황에서 통제 주제를 매핑하는 규칙을 중복하지 않는다. |
| 사건 특징 | `case_features_for()` | OCR과 답변의 사례 특징 매핑을 기존 함수에 추가한다. |
| 분석 조합 | `analyze_case()` | 위험도·신호·사례·행동 카드의 서버 최종 조합 지점이다. |
| API 계약 | `backend/app/schemas.py` | 새 요청·응답 타입을 만들기 전에 `AnalyzeRequest`·`AnalyzeResponse`를 확장할 수 있는지 확인한다. |
| 프론트 API 호출 | `frontend/lib/api.ts`의 `requestAnalysis()` | `page.tsx`에서 분석 fetch를 직접 새로 작성하지 않는다. |

다음 모듈은 documented responsibility gap 없이는 만들지 않는다: `rag.py`, `vector_search.py`, `similarity_service.py`, 대체 OCR 초기화, 중복 위험도 서비스, 같은 역할의 별도 분석 endpoint. 프론트 fallback은 표시용 안전망이며 백엔드의 최종 위험도 규칙을 대체하지 않는다.

작업 전 검색 명령:

```bash
rg -n "OCRService|mask_sensitive_data|CaseRetriever|KnowledgeRetriever|build_guidance_query|analyze_case|requestAnalysis" backend frontend
```

## 8. API 계약

### `GET /health`

서버 상태를 확인한다. 정상 응답은 `{"status": "ok"}`다.

### `POST /api/ocr`

JPG·PNG 파일을 받아 파일별 마스킹 OCR 텍스트와 `combined_text`, 순서 유지·정규화·중복 제거한 `url_candidates`·`phone_candidates`를 반환한다. 최대 5장, 파일당 10MB 제한과 실제 이미지 형식 검증이 있으며 원본은 저장하지 않는다. 분석 결과를 조합하지 않는다.

### `POST /api/analyze`

첨부파일 없이 `AnalyzeRequest`를 받아 규칙 기반 위험 신호, 비슷한 사례, 행동 카드와 공식 출처를 반환한다.

```json
{
  "situation": "suspicious",
  "channels": ["message", "web_qr"],
  "answers": {
    "financial_loss": "none",
    "digital_action": ["link_clicked"]
  },
  "additional_info": {
    "url": "https://example.com",
    "description": "택배 조회를 하라고 했어요."
  },
  "has_attachment": false,
  "attachment_count": 0,
  "ocr_text": ""
}
```

### `POST /api/analyze-with-attachments`

`payload` JSON 문자열과 `files` multipart 필드를 받아 파일 형식·용량·이미지를 검증하고 `OCRService.extract_text()`를 수행한다. 원문에서 URL·전화번호 후보를 먼저 추출한 뒤 `mask_sensitive_data()`를 거친 텍스트를 `AnalyzeRequest.ocr_text`에 합쳐 `analyze_case()`를 호출한다. 상황과 무관하게 후보 외부 조회를 자동 활성화하고, 원본 이미지는 요청 메모리에서만 처리한다.

### 응답 의미

- `risk_level`: `urgent`, `caution`, `unclear`
- `signals`: 입력에서 확인한 위험 신호
- `similar_cases`: 수법 비교용 공식 사례. 사기 확정이 아니다.
- `ocr_url_candidates`: 첨부 OCR에서 정규화한 URL 후보. 두 상황 모두 외부 조회 대상에 포함한다.
- `ocr_phone_candidates`: 첨부 OCR에서 마스킹 전 추출한 전화번호 후보. 상대방·사기 번호 판정이 아니며 사용자 선택 전에는 신고 필드에 적용하지 않는다.
- `external_checks`: URL·전화번호별 조회 상태, 직접 입력/OCR 출처, NAVER 사기 문맥 키워드, 한계, 조회 시각.
- `actions`: 지금 해야 할 행동과 단계·연락처·공식 `sources`
- `sources`: `document_id`, `chunk_id`, `action_topics`, 제목, 설명, 기관, 게시일, HTTPS 원문 URL
- `disclaimer`: 금융회사·공식기관 확인이 필요하다는 안내

## 9. 공식 지식 카탈로그 유지보수

### 파일 형식

`backend/data/knowledge/`에는 공식 자료 하나당 JSON 파일 하나를 둔다. 문서의 필수 필드는 `document_id`, `title`, `institution`, `source_url`, `verified_at`, `guidance_chunks`다. `published_at`은 선택할 수 있지만 제공하면 ISO 날짜여야 한다.

각 `guidance_chunks` 원소는 `chunk_id`, `action_topics`, `situations`, `trigger_features`, `summary`, `content`, `steps`를 필수로 가지며 필요하면 `contact`를 둔다. 유사 사례 노출 여부를 제어하는 `include_in_similar_cases`는 청크가 아니라 문서 최상위에 둔다. `action_topics`는 다음 13개 통제 주제 중 하나 이상이어야 한다.

```text
transfer_stop, card_payment, credential_exposure, identity_exposure,
malicious_app, smishing_quishing, impersonation_verification, online_trade,
loan_fee, investment_crypto, cash_voucher, police_evidence, general_stop
```

### 검색과 평가

`KnowledgeRetriever`는 먼저 `action_topics`·`situations` 후보를 제한하고, 문자 단위 TF-IDF 유사도 75%와 주제 일치도 25%를 합산한다. 행동 카드에는 가능한 한 해당 행동의 `document_id`, `chunk_id`, `action_topics`를 노출한다. 검색 결과가 없다는 사실을 `사기 아님`으로 해석하지 말고 `판단 어려움`으로 안내한다.

평가 fixture는 `backend/tests/fixtures/guidance_retrieval_cases.json`의 30개 사례다. 현재 fixture query 평가의 게이트는 Top-1 ≥80%, Top-3 ≥90%, 안전 주제 불일치 0건이다. `analysis_benchmark_cases.json` 16건은 `AnalyzeRequest` → `build_guidance_query()` → `/api/analyze` action sources의 실제 운영 경로를 별도로 검증한다.

### 유지보수 명령

```bash
cd backend
PYTHONPATH=. python scripts/validate_knowledge_catalog.py
python -m pytest -q tests/test_guidance_evaluation.py
python -m pytest -q
```

새 문서를 추가하거나 수정할 때는 원문 URL·기관·게시일·검증일·청크별 단계·주제·연락처를 확인하고, 기존 문서와 출처 URL·문서 ID가 중복되지 않는지 확인한다. 실행 중 자동 크롤링이나 live web search를 추가하지 않는다.

## 10. 실행과 검증

### 백엔드 실행

```bash
cd backend
python -m pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

헬스 체크: `http://localhost:8000/health`

### 프론트엔드 실행

```bash
cd frontend
npm install
cp .env.example .env.local
# 필요하면 .env.local의 NEXT_PUBLIC_API_BASE_URL을 백엔드 주소로 수정
npm run dev
```

기본 API 주소는 `http://localhost:8000`이며 배포·원격 백엔드에서는 `NEXT_PUBLIC_API_BASE_URL`을 설정한다. `requestAnalysis()`가 JSON과 multipart 요청을 담당하고, 백엔드 실패 시 프론트의 결정적 fallback이 화면을 유지한다.

### 현재 기준 전체 검증

```bash
cd backend
PYTHONPATH=. python scripts/validate_knowledge_catalog.py
PYTHONPATH=. python scripts/validate_case_catalog.py
PYTHONPATH=. python scripts/evaluate_quality.py
python -m pytest -q

cd ../frontend
npm test
npm run typecheck
npm run build
```

기준 기록은 카탈로그 30개 문서·69개 청크·13개 주제, 공식 사례 24개·공식 출처 10개, 백엔드 122 passed와 기존 Starlette/httpx 경고 1개, 프론트 10 tests·typecheck·build 성공이다. 데스크톱과 390px 모바일 결과 화면, Google Web Risk 위험 URL 실응답까지 브라우저에서 확인했다.

## 11. 후속 로드맵

### P0 — 완료·회귀 유지

1. `trade_status` 위험도 매핑과 백엔드·프론트 fallback 일치
2. 실제 `AnalyzeRequest` 기반 query 생성 및 `/api/analyze` 행동 출처 계약 평가
3. JSON 15초·multipart OCR 45초 timeout, 안전 fallback, pending 해제
4. 공식기관 exact host allowlist와 URL 보안 검증

### P1 — 데이터·보안

- 카탈로그 모든 source link가 실제 원문으로 열리는지 점검하는 source-link check 추가
- 공식 문서 추가·수정의 검증, 변경 이력, 이전 데이터 보존을 포함한 카탈로그 update automation 설계
- 원본 OCR·마스킹 전후 텍스트가 서버 로그와 오류 추적에 남지 않는지 privacy/logging review
- 업로드 수·크기·실제 이미지 형식, OCR 입력의 신뢰할 수 없는 지시문 처리, API key 보관 점검

### P2 — 제품·배포·선택 기능

- 실제 고령 사용자 사용성 테스트와 글자 크기·대비·버튼·오류 메시지 후속 조정
- Docker에서 PaddleOCR 모델 다운로드·캐시, CORS 배포 origin 제한, `NEXT_PUBLIC_API_BASE_URL`, 이미지·OCR 비저장 동작 검증
- 필요성이 확인된 뒤에만 LLM 설명을 도입한다. LLM에는 마스킹된 출력·질문·검색 결과만 전달하고 위험도와 긴급 행동 순서는 규칙 기반으로 유지한다. 키 미설정·장애 시 현재 fallback을 유지한다.

이미 완료된 공식 카탈로그 확장·피해 흐름·행동별 출처 연결은 P0/P1 아이디어로 되돌리지 않고 3·4절의 완료 사실로 유지한다.

## 12. 추천 작업 분담

### 팀원 A — 백엔드·분석

- `analysis.py`, `retrieval.py`, `knowledge_catalog.py`, `main.py`의 기존 책임을 먼저 확인한다.
- P0 위험도 매핑, production-query 평가, 공식 출처 검증을 담당한다.
- `analyze_case()`와 기존 retriever를 확장하고 위험도 결정을 LLM으로 대체하지 않는다.
- API 계약 테스트와 전체 백엔드 검증을 함께 갱신한다.

### 팀원 B — 프론트엔드·사용자 흐름

- `frontend/app/page.tsx`의 단계 상태·조건부 질문·fallback을 재사용한다.
- `frontend/lib/api.ts`의 `requestAnalysis()`를 통해 timeout과 요청 처리를 보완한다.
- 직접 fetch를 새로 만들지 않고, pending·오류·결과·연락처 CTA를 검증한다.
- P0-1의 backend 결과와 frontend fallback 규칙이 일치하는지 확인한다.

### 팀원 C — 공식 데이터·검증·배포

- `backend/data/knowledge/`의 원문 호스트·문서 ID·청크 주제·검증일을 관리한다.
- 30개 fixture와 production-query 평가의 차이를 문서화한다.
- source-link check, privacy/logging review, Docker·CORS·배포 검증을 담당한다.
- 공식 출처가 아닌 내용을 카탈로그에 추가하지 않는다.

공통 모듈 소유권은 분리하되, OCR·검색·위험도·분석 endpoint를 각자 복제하지 않는다. 여러 역할이 같은 모듈을 수정하면 먼저 책임 범위를 문서와 테스트로 합의한다.

## 13. Codex 작업 체크리스트

모든 작업은 다음 순서로 시작한다.

```text
[ ] README.md 읽기
[ ] backend/README.md 읽기
[ ] docs/TEAM_HANDOFF.md 읽기
[ ] git status --short --branch와 현재 브랜치 확인
[ ] 기존 OCR/retrieval/analysis 함수 검색
[ ] 요청 기능이 기존 모듈 확장으로 해결되는지 판단
[ ] backend/app/schemas.py와 frontend/lib/api.ts 타입·계약 확인
[ ] 관련 테스트의 현재 기대값 확인
[ ] 변경 범위를 문서화하고 필요한 검증 명령 결정
[ ] 생성 파일·캐시·dependency directory·사용자 자료를 변경 목록에서 제외
```

권장 첫 검색:

```bash
rg -n "OCRService|mask_sensitive_data|CaseRetriever|KnowledgeRetriever|build_guidance_query|analyze_case|requestAnalysis" backend frontend
```

P0 작업을 시작할 때는 해당 acceptance criteria를 먼저 테스트로 표현하고, 새 모듈이나 endpoint가 필요하다고 판단되면 기존 책임으로 해결할 수 없는 documented responsibility gap을 남긴다.

## 14. 브랜치·커밋 규칙

- 작업은 현재 지정된 worktree의 작업 브랜치에서 한다. 새 브랜치가 필요하면 `codex/` 접두사를 사용한다.
- 기능·문서 커밋을 섞지 않는다. 이번 문서 작업의 커밋 메시지는 `docs: refresh team handoff status`다.
- 이번 작업에서 product 변경 파일은 `docs/TEAM_HANDOFF.md` 하나만 스테이징한다.
- HWPX, generated `next-env.d.ts`, `node_modules`, 캐시, 의존성 디렉터리, unrelated plan/spec, 사용자 자료는 스테이징·커밋하지 않는다.
- 커밋 전에 `git diff --check`, `git status --short`, `git diff --name-only HEAD`를 확인한다.
- 문서의 명령과 수치가 실제 검증 결과와 달라지면 먼저 문서를 고치고, 검증 실패를 성공으로 보고하지 않는다.

## 15. 현재 결론

금융 SOS는 입력·OCR·마스킹·규칙 분석·사례 검색·공식 대응 검색·행동 카드까지 연결된 프로토타입이며, 공식 지식 카탈로그와 피해 흐름은 main에 반영되어 있다. 지금 필요한 일은 새 RAG나 새 OCR을 만드는 것이 아니라, 네 P0를 기존 `analysis.py`, `retrieval.py`, `knowledge_catalog.py`, `api.ts`, `page.tsx`, 테스트 계약 안에서 완성하는 것이다.

온라인 거래 위험도 매핑, 실제 `AnalyzeRequest` 기반 행동 출처 평가, JSON 15초·첨부 OCR 45초 timeout, URL exact host 검증은 현재 회귀 기준으로 보호한다. 후속 P1·P2 작업도 공식기관 확인, 원본 이미지 비저장, 마스킹 우선, 안전한 fallback이라는 서비스 경계를 유지해야 한다.
