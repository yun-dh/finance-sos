# 금융 SOS 팀 인수인계 문서

> 팀원이 Codex로 작업을 이어갈 때 먼저 읽는 문서
>
> 기준일: 2026-08-09
>
> 현재 `main` 커밋: `539e9c2 feat: expand finance sos case analysis`

## 1. 서비스 한 줄 설명

금융사기가 의심되거나 피해가 발생한 사용자가 최소한의 자료와 질문 답변만으로 자신의 상황을 정리하고, 공식 자료와 유사한 사기 사례 및 먼저 해야 할 행동을 확인할 수 있도록 돕는 웹 서비스다.

핵심 원칙은 다음과 같다.

- 사용자가 처음부터 많은 자료를 제출하지 않도록 한다.
- `사기 확정`처럼 단정하지 않고 `긴급`, `주의`, `판단 어려움`으로 안내한다.
- 유사 사례와 실제 대응 방안을 분리한다.
- 원본 이미지는 저장하지 않고 OCR 처리 중 메모리에서만 사용한다.
- 최종 판단과 신고·지급정지는 거래 금융회사와 공식 기관에 확인하도록 안내한다.

## 2. 현재 구현 상태

### 완료된 범위

- Next.js + React + TypeScript 기반 데스크톱 웹 UI
- FastAPI 분석 서버
- 홈 화면의 두 가지 진입점
  - `사기가 의심돼요`
  - `사기 당했어요`
- 연락 경로 복수 선택
  - 문자·메신저, 전화, 이메일, 웹사이트·QR코드, 앱, SNS·온라인 거래, 기타
- 상황별 자료 입력
  - JPG·PNG 스크린샷 최대 5장
  - URL, 전화번호, 앱 이름, 직접 입력
  - 자료 없이 질문만으로 진행
- 상황별 최소 질문
  - 공통 질문 → 연락 경로별 질문 → 위험 신호가 있을 때 추가 질문
- 로컬 PaddleOCR 기반 이미지 텍스트 추출
- OCR 결과의 개인정보 마스킹
  - 전화번호, 계좌번호, 카드번호, 주민등록번호, 이메일 등
- OCR 결과·질문 답변·추가 정보를 합친 위험 신호 분석
- 규칙 기반 3단계 위험도 판정
- 공식 자료 기반 로컬 검색
  - 구체적 사례 24개
  - 공식 대응 지식 문서 30개, 청크 69개
- 사례 검색 결과에 사건 흐름, 매칭 특징, 기관, 원문 URL 표시
- 유사 사례를 가로 카드로 표시
- 유사 사례 영역과 대응 방안 영역 분리
- OCR, 사례 검색, API에 대한 백엔드 테스트
- `사기 당했어요`에서 앱 권한 허용·원격제어·기기 이상을 긴급 위험으로 처리
- `사기 당했어요` 대응 카드에 행동별 구체 단계, 공식 연락처, `KnowledgeRetriever`가 찾은 공식 근거 링크 표시
- 분석 API 응답이 완료된 뒤 결과 화면으로 이동하고, API 실패 시 기본 안내임을 표시
- README에 현재 기능·한계·실행·테스트 방법 정리

### 아직 프로토타입인 범위

- LLM을 이용한 자연어 설명 생성은 아직 연결하지 않았다.
- 실행 중 인터넷을 검색하거나 자동 크롤링하지 않는다.
- 임베딩 모델·벡터 데이터베이스가 아니라 로컬 TF-IDF 문자 n-gram과 주제 메타데이터 검색이다.
- 공식 대응 검색은 13개 통제 주제와 `KnowledgeRetriever`를 사용한다.
- 현재 LLM은 사용하지 않는다.
- `CaseRetriever`는 유사 사기 수법·사례용, `KnowledgeRetriever`는 대응 행동의 공식 근거용으로 역할을 나눈다.
- 실제 경찰 신고·지급정지 API를 직접 호출하지 않는다.
- 사용자 계정, 분석 이력 저장, 원본 이미지 저장은 구현하지 않았다.
- 공식 자료 자동 수집·주기적 갱신 파이프라인은 아직 없다.

## 3. 현재 사용자 흐름

```text
홈
  → 상황 선택
  → 연락 경로 복수 선택
  → 선택 경로에 맞는 자료 선택 입력
  → 공통/경로별 최소 질문
  → OCR + 개인정보 마스킹
  → 규칙 기반 위험 신호 + 사례 검색
  → 위험도/의심 신호/유사 사례/구체 단계·공식 출처가 포함된 대응 방안 표시
```

### `사기가 의심돼요`

1. 어떤 방식으로 연락받았는지 복수 선택한다.
2. 선택한 경로에 필요한 스크린샷과 선택 정보를 입력한다.
3. 돈을 보냈는지, 개인정보를 입력했는지, 링크·앱을 실행했는지 등을 묻는다.
4. 첨부파일이 있으면 FastAPI에서 OCR을 실행한다.
5. OCR 결과와 답변을 함께 사용해 위험 신호와 유사 사례를 만든다.
6. 결과에서 유사한 수법을 먼저 보여주고, 별도의 대응 방안 영역에서 행동 순서를 안내한다.

### `사기 당했어요`

분석 API는 `situation="victimized"`를 지원한다. 송금·결제 또는 금융정보 노출이 확인되면 `urgent`를 반환하고, 거래 금융회사 연락·지급정지 가능 여부 확인·증거 보관 등을 우선 안내한다. 각 `actions` 항목은 `steps`, `contact`, `sources`를 포함할 수 있으며, `sources`는 행동별 검색어를 우선 적용한 공식 지식 문서 결과다.

이 흐름에서도 OCR과 사례 검색을 새로 만들지 말고 아래의 공통 모듈을 그대로 사용한다.

## 4. 공식 대응 지식 카탈로그 유지보수

공식 기관 자료는 `backend/data/knowledge/`에 자료별 JSON 파일 하나로 관리한다. 한 문서에서 서로 다른 대응 근거가 있으면 같은 파일의 `guidance_chunks`를 여러 개 둔다. 현재 30개 문서·69개 청크이며 통제 주제는 다음 13개다.

```text
transfer_stop, card_payment, credential_exposure, identity_exposure,
malicious_app, smishing_quishing, impersonation_verification, online_trade,
loan_fee, investment_crypto, cash_voucher, police_evidence, general_stop
```

`KnowledgeRetriever`는 먼저 `action_topics`와 `situations`를 기준으로 후보를 좁힌 뒤, 문자 단위 TF-IDF 점수 75%와 주제 일치 점수 25%를 결합한다. 자료를 추가할 때는 이 카탈로그와 retriever를 확장하며, 별도의 RAG·retriever·임베딩·벡터 DB 모듈을 만들지 않는다.

카탈로그 변경 후 실행할 명령:

```bash
cd backend
PYTHONPATH=. python scripts/validate_knowledge_catalog.py
python -m pytest -q
```

검색 회귀 평가는 30개 fixture를 사용한다. 통과 기준은 Top-1 80% 이상, Top-3 90% 이상, 안전 주제 불일치 0건이다.

공식 연락처 역할은 반드시 구분한다.

| 연락처 | 역할 |
| --- | --- |
| 1394 | 전기통신금융사기 통합 신고·상담 |
| 112 | 긴급 출동·현재 진행 중인 위험 신고 |
| 1332 | 금융감독원 금융 상담·민원 |
| 118 | KISA 스미싱·큐싱·악성 링크 상담 |

현재 서비스는 실시간 웹 검색·자동 크롤링·임베딩 모델·벡터 데이터베이스·LLM을 사용하지 않는다. 공식 지식 검색은 기존 `backend/app/services/retrieval.py`의 `KnowledgeRetriever`와 카탈로그를 재사용한다. OCR도 기존 `OCRService`를 재사용하며, 기능 추가 시 중복 모듈을 만들지 않는다.

## 5. 코드 구조와 재사용해야 할 모듈

```text
frontend/
  app/page.tsx       # 전체 단계형 UI와 화면 상태
  lib/api.ts         # 분석 API 요청, 첨부파일 FormData 처리

backend/
  app/main.py        # FastAPI 엔드포인트, 업로드 검증, OCR 호출
  app/schemas.py     # 요청/응답 Pydantic 스키마
  app/services/
    ocr.py           # PaddleOCR, 이미지 처리, 개인정보 마스킹
    retrieval.py     # 지식 문서/사례 검색
    analysis.py      # 위험 신호, 위험도, 사례·대응 결과 조합
  data/cases/        # 구체적 공식 사례 카탈로그
  data/knowledge/    # 공식기관 지식 문서
  tests/             # API/OCR/검색 테스트
```

### 반드시 먼저 재사용할 모듈

| 목적 | 기존 파일/함수 | 사용 규칙 |
| --- | --- | --- |
| 이미지 OCR | `backend/app/services/ocr.py`의 `OCRService` | 새 OCR 클래스를 만들지 말고 기존 서비스에 필요한 기능을 추가한다. |
| 개인정보 마스킹 | `mask_sensitive_data()` | OCR 결과, LLM 입력, 로그 출력 전에 공통 함수로 마스킹한다. |
| 공식 사례 검색 | `CaseRetriever` | 새로운 사례 검색기나 별도의 코사인 유사도 코드를 만들지 않는다. |
| 공식 지식 검색 | `KnowledgeRetriever` | 기관 안내 문서 검색이 필요하면 기존 클래스를 확장한다. |
| 검색어 생성 | `build_retrieval_query()` | 질문·추가 정보·OCR을 합치는 규칙은 이 함수에서 관리한다. |
| 사건 특징 추출 | `case_features_for()` | 특징 규칙을 추가할 때 기존 OCR/답변 특징 매핑을 확장한다. |
| 분석 조합 | `analyze_case()` | 위험도·신호·유사 사례·대응 방안의 최종 조합 지점이다. |
| API 계약 | `backend/app/schemas.py` | 새 응답을 만들기 전에 기존 `AnalyzeRequest`, `AnalyzeResponse`를 확장할지 검토한다. |
| 프론트 API 호출 | `frontend/lib/api.ts`의 `requestAnalysis()` | 페이지에서 직접 fetch를 새로 작성하지 않는다. |

## 6. 중복 구현 방지 규칙 — Codex 작업 필수

새 작업을 시작하기 전에 반드시 기존 구현을 검색한다.

```bash
rg -n "OCRService|mask_sensitive_data|CaseRetriever|KnowledgeRetriever|analyze_case|requestAnalysis" backend frontend
```

다음 규칙을 지킨다.

1. OCR이 필요하다는 이유로 `ocr_new.py`, `ScreenshotOCR`, 별도 PaddleOCR 초기화 코드를 만들지 않는다. `ocr.py`를 재사용하거나 그 안에 기능을 확장한다.
2. RAG·유사도 검색이 필요하다는 이유로 `rag.py`, `vector_search.py`, `similarity_service.py`를 새로 만들지 않는다. 현재는 `retrieval.py`의 `KnowledgeRetriever`와 `CaseRetriever`가 담당한다.
3. 위험도 계산을 프론트와 백엔드에 각각 만들지 않는다. 최종 판정은 `analysis.py`에서 관리하고, 프론트는 응답을 표시한다.
4. 기존 Pydantic 스키마와 이름이 겹치는 새 요청·응답 타입을 만들지 않는다. 기존 스키마를 확장할 때는 프론트 타입도 함께 수정한다.
5. 기존 API와 같은 역할의 엔드포인트를 추가하지 않는다. 필요한 기능이 있으면 `/api/analyze`, `/api/ocr`, `/api/analyze-with-attachments` 중 어디에 속하는지 먼저 판단한다.
6. Codex용 스킬이나 프로젝트 문서를 새로 만들기 전에 기존 문서와 스킬을 확인한다. 같은 OCR/RAG/분석 작업을 위한 중복 스킬을 만들지 않는다.
7. 기능 구현 전 `README.md`, `backend/README.md`, 이 문서를 읽고 현재 구조와 한계를 확인한다.
8. 새 모듈이 정말 필요한 경우에는 기존 모듈로 처리할 수 없는 이유와 책임 범위를 PR 설명에 적는다.

## 7. 백엔드 API 계약

### `GET /health`

서버 상태 확인용이다.

### `POST /api/analyze`

첨부파일 없이 질문 답변과 추가 정보만 분석한다.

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

### `POST /api/ocr`

JPG·PNG 파일을 받아 OCR 결과만 반환한다. 현재 원본 파일은 저장하지 않는다.

### `POST /api/analyze-with-attachments`

`payload`라는 JSON 문자열과 `files`를 multipart form으로 받아 다음 순서로 처리한다.

```text
파일 형식/용량 검증
  → 이미지 유효성 검증
  → OCRService.extract_text()
  → mask_sensitive_data()
  → AnalyzeRequest.ocr_text에 결합
  → analyze_case()
```

### 응답의 의미

- `risk_level`: `urgent`, `caution`, `unclear`
- `signals`: 입력에서 확인한 의심 신호
- `similar_cases`: 사기 확정이 아니라 입력과 유사한 공식 사례
- `actions`: 지금 먼저 할 행동
- `disclaimer`: 공식기관 확인이 필요하다는 안내

현재 LLM을 추가하더라도 `risk_level`과 `actions`를 LLM이 임의로 결정하게 하지 않는다. 규칙 기반 결과와 공식 검색 결과를 우선 근거로 사용하고, LLM은 마스킹된 정보의 설명·요약을 보조하는 방향이 안전하다.

## 8. OCR·검색·분석 데이터 흐름

```text
스크린샷
  → OCRService
  → 마스킹된 OCR 텍스트
       ├─ ocr_signals()                # 위험 신호 규칙
       ├─ build_retrieval_query()      # 답변/추가정보/OCR 통합 검색어
       ├─ build_guidance_query()       # 대응 절차용 검색어 확장
       └─ case_features_for()          # 사건 특징 추출

검색어 + 특징
  → CaseRetriever.search()
  → 구체적 공식 사례 3개

질문/추가정보/OCR + 행동별 검색어
  → KnowledgeRetriever.search()
  → 대응 카드의 구체 단계·공식 출처

위험 신호 + 사례 + 규칙
  → analyze_case()
  → AnalyzeResponse
```

### 현재 검색 방식

- 사례 카탈로그: `backend/data/cases/*.json`
- 공식 지식 문서: `backend/data/knowledge/*.json`
- 검색 알고리즘: 문자 단위 TF-IDF n-gram + 구조화 특징 겹침 점수
- 사례 점수: 문자 유사도와 특징 점수를 결합
- 현재 `/api/analyze`의 결과 카드는 `CaseRetriever`를 사용한다.
- `KnowledgeRetriever`는 대응 카드별 행동어를 우선 검색하고, 전체 상황 검색은 보조 검색으로 사용한다.
- 대응 출처가 낮은 유사도만 보이면 일반 문서를 억지로 표시하지 않도록 결과를 걸러낸다.

따라서 다음 단계에서 `RAG를 추가`할 때도 새로운 RAG 시스템을 만드는 것이 아니라, 기존 `retrieval.py`의 공식 문서 카탈로그와 검색어 확장을 개선하는 작업으로 정의한다.

## 9. 앞으로 진행할 작업

### 우선순위 P0 — 서비스 핵심 완성

- [x] `KnowledgeRetriever`를 `사기 당했어요` 대응 카드에 연결하고, `Action.steps`, `Action.contact`, `Action.sources`로 구체 단계·연락처·공식 출처를 응답한다.
- [ ] 사례 카드에 표시되는 출처 URL이 실제 원문으로 열리는지 점검한다.
- [ ] LLM을 도입할 경우 마스킹된 OCR·질문 답변·검색 결과만 전달한다.
- [ ] LLM의 역할을 `설명·요약·추가 확인 질문 생성`으로 제한하고, 위험도와 긴급 대응 순서는 규칙 기반으로 유지한다.
- [ ] LLM 장애·API 키 미설정 시에도 현재 규칙 기반 결과가 그대로 동작하도록 fallback을 유지한다.
- [x] 프론트의 분석 API 응답 대기와 API 실패 기본 안내를 연결했다. OCR 실패·검색 결과 없음 상태는 추가 점검이 필요하다.

### 우선순위 P1 — 데이터와 검색 품질

- [ ] 공식기관 자료를 추가할 때 `case_id`, `case_summary`, `flow`, `features`, `source_url`, `institution`, `published_at`을 필수로 채운다.
- [ ] 새 사례를 추가할 때 기존 사례와 중복되는지 확인한다.
- [ ] 사례마다 대표 입력 문장을 테스트 fixture로 추가한다.
- [ ] 검색 결과가 없을 때 `사기 아님`으로 해석하지 않고 `판단 어려움`으로 표시한다.
- [ ] 공식 자료 갱신 시 수동 JSON 수정 대신 검증 스크립트와 자료 버전을 도입한다.
- [ ] 최신 문서 자동 수집은 출처 허용 범위, robots/이용약관, 변경 이력, 실패 시 기존 데이터 보존을 먼저 정한 뒤 구현한다.

### 우선순위 P1 — 보안·개인정보

- [ ] 서버 로그에 원본 OCR이나 개인정보가 남지 않는지 확인한다.
- [ ] LLM 호출 전 마스킹 누락 테스트를 추가한다.
- [ ] OCR 텍스트 안의 지시문을 시스템 명령으로 취급하지 않는다. OCR은 신뢰할 수 없는 사용자 입력이다.
- [ ] 업로드 파일 수·크기·확장자·실제 이미지 형식 검증을 유지한다.
- [ ] 원본 이미지 저장을 도입할 경우 저장 기간, 접근 권한, 삭제 정책, 사용자 동의를 먼저 설계한다.
- [ ] API 키는 `.env`나 시크릿 저장소로만 관리하고 Git에 커밋하지 않는다.

### 우선순위 P2 — 제품 완성도

- [ ] `사기 당했어요` 흐름에서 거래 내역·피해 시점·정보 노출 질문을 실제 UX로 점검한다.
- [ ] 고령 사용자를 대상으로 글자 크기, 대비, 버튼 문구, 오류 메시지를 테스트한다.
- [ ] 분석 결과를 저장하지 않는다는 문구와 실제 동작이 일치하는지 확인한다.
- [ ] 공식기관 연락처와 링크를 별도 데이터로 관리하고 변경 시 쉽게 갱신할 수 있게 한다.
- [ ] 모바일 대응이 필요해질 경우 데스크톱 우선 레이아웃을 깨지 않는 범위에서 추가한다.

### 우선순위 P2 — 배포

- [ ] 백엔드 PaddleOCR 모델 다운로드와 캐시 동작을 Docker에서 확인한다.
- [ ] 프론트의 `NEXT_PUBLIC_API_BASE_URL`을 배포 환경에 맞게 설정한다.
- [ ] CORS 허용 origin을 배포 도메인으로 제한한다.
- [ ] 이미지와 OCR 결과가 저장되지 않는지 배포 환경에서도 확인한다.
- [ ] 실제 서버에서 Backend 테스트와 Frontend build를 다시 실행한다.

## 10. 추천 작업 분담

팀원이 3명이라면 다음처럼 나누되, 공통 모듈은 중복 구현하지 않는다.

### 팀원 A — 백엔드·LLM 연결

- `analysis.py`와 `retrieval.py`의 기존 흐름을 먼저 이해한다.
- KnowledgeRetriever 연결 또는 LLM 설명 생성을 담당한다.
- 위험도 결정 로직을 LLM으로 대체하지 않는다.
- API 스키마와 테스트를 함께 수정한다.

### 팀원 B — 프론트엔드·사용자 흐름

- `frontend/app/page.tsx`의 기존 단계 상태를 재사용한다.
- `frontend/lib/api.ts`의 `requestAnalysis()`를 통해 API를 호출한다.
- 새 페이지에서 OCR fetch나 분석 fetch를 직접 중복 작성하지 않는다.
- 로딩·오류·검색 결과 없음 UI를 추가한다.

### 팀원 C — 공식 데이터·검증·배포

- `backend/data/cases/`와 `backend/data/knowledge/`의 출처와 중복을 관리한다.
- 대표 상황별 검색 평가 데이터를 만든다.
- Docker와 배포 환경에서 OCR·API·CORS를 확인한다.
- 공식 출처가 아닌 내용을 사례 데이터에 임의로 추가하지 않는다.

## 11. 작업 시작 전 Codex 체크리스트

```text
[ ] README.md 읽기
[ ] backend/README.md 읽기
[ ] 이 문서 읽기
[ ] git status와 현재 브랜치 확인
[ ] 기존 OCR/RAG/분석 함수 검색
[ ] 요청 기능이 기존 모듈 확장으로 해결되는지 판단
[ ] 변경할 API 스키마와 프론트 타입 확인
[ ] 테스트 추가 위치 결정
```

권장 확인 명령:

```bash
git status --short --branch
rg -n "OCRService|mask_sensitive_data|CaseRetriever|KnowledgeRetriever|analyze_case|requestAnalysis" backend frontend
```

## 11. 검증 명령

```bash
cd backend
python -m pytest -q

cd ../frontend
npm run typecheck
npm run build
```

현재 기준 검증 결과:

- Backend: `24 passed`, 경고 1개
- Frontend: TypeScript 검사 성공
- Frontend: Next.js production build 성공
- `git diff --check`: 통과

## 12. 작업·브랜치 규칙

- `main`에 직접 기능을 개발하지 않고 `agent/<작업명>` 브랜치를 사용한다.
- 커밋 전 백엔드 테스트와 프론트 typecheck/build를 실행한다.
- HWPX 등 공모전 제출 자료는 소스 변경과 분리하고 임의로 커밋하지 않는다.
- 기능 변경에는 관련 테스트를 함께 추가한다.
- 기존 모듈을 재사용했다면 커밋 또는 PR 설명에 재사용한 파일을 적는다.
- 새 모듈을 만들었다면 기존 모듈로 해결할 수 없었던 이유와 새 모듈의 단일 책임을 적는다.

## 13. 현재 단계의 결론

`사기가 의심돼요`와 `사기 당했어요`의 핵심 프로토타입은 동작한다. 피해 흐름은 송금·정보 노출뿐 아니라 앱 권한·원격제어 위험도 긴급 상황으로 처리한다. 다음 핵심 과제는 기능을 다시 만드는 것이 아니라, 기존 OCR·검색·분석 파이프라인 위에 공식 지식 출처와 제한적인 LLM 설명을 안전하게 연결하고, 실제 자료 업데이트·오류 처리·배포 검증을 완성하는 것이다.
