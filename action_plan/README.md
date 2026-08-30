# 금융 SOS

금융 SOS는 금융사기가 의심되거나 이미 피해를 본 사용자가 최소한의 입력으로 상황을 정리하고, 공식 자료 기반의 유사 사례·위험 신호·우선 대응 절차를 확인하도록 돕는 웹 서비스 프로토타입입니다.

> 사기 여부를 확정하거나 신고·지급정지를 자동 실행하지 않습니다. 금전 피해가 발생했다면 거래 금융회사와 경찰 등 공식 기관에 바로 연락해야 합니다.

## 서비스 흐름

```text
상황 선택 → 자료 입력 → OCR·마스킹 → 맞춤 질문 → 사례·대응 분석 → 결과·신고 도우미
```

### 1. 두 가지 시작 상황

- **사기가 의심돼요**: 문자·전화·URL·앱 등의 위험 신호를 확인하고 유사 수법과 다음 행동을 안내합니다.
- **사기 당했어요**: 피해 사실을 정리하고 증거 준비, 긴급 조치, 신고 내용 초안을 안내합니다.

### 2. 선택적 자료 입력

사용자는 문자·메신저, 전화, 이메일, 웹사이트·QR, 앱, SNS·온라인 거래 등을 복수 선택합니다. 선택한 경로에 따라 JPG·PNG 스크린샷(최대 5장), URL, 전화번호, 앱 이름, 상황 설명을 선택적으로 입력합니다. 원본 이미지는 저장하지 않고 요청 처리 중 메모리에서만 사용합니다.

### 3. OCR과 개인정보 마스킹

FastAPI 서버에서 PaddleOCR을 로컬 실행해 이미지 텍스트를 추출합니다. 전화번호, 계좌번호, 카드번호, 주민등록번호, 이메일을 마스킹한 뒤 분석에 전달합니다.

OCR 단서는 링크·QR, 앱 설치·원격제어, 송금 요구, 인증번호·신분증 요구, 기관 사칭 등을 찾는 데 쓰입니다. 단, OCR만으로 사용자의 실제 행동을 확정하지 않고 송금·링크 클릭·정보 전달 여부는 직접 확인합니다.

### 4. Question Bank 기반 맞춤 질문

`POST /api/triage/next`는 검토 가능한 Question Bank에서 현재 상황에 필요한 다음 질문 하나를 선택합니다.

- 연락 경로, 직접 입력값, OCR 단서, 이전 답변을 함께 반영
- OCR로 확인된 기관명·요구 내용의 반복 질문 최소화
- 사용자의 실제 행동·피해 여부는 반드시 직접 확인
- URL·앱·온라인 거래 단서가 없으면 해당 질문을 생략

백엔드가 꺼진 개발 환경에서는 화면이 멈추지 않도록 프런트엔드 fallback 흐름을 사용합니다.

### 5. 사례 검색과 공식 대응 안내

| 검색기 | 데이터 | 결과에서의 역할 |
| --- | --- | --- |
| `CaseRetriever` | 구조화된 공식 사기 사례 | 유사 수법, 사건 흐름, 일치한 특징 |
| `KnowledgeRetriever` | 금융당국·경찰 등 공식 대응 문서 | 지금 해야 할 일과 공식 근거 |

사례는 `fraud_family`, `impersonated_entity`, `contact_channels`, `requested_actions`, `victim_actions`, `compromise_states` 등 11개 Profile 축으로 구조화합니다. 검색은 TF-IDF 문자 n-gram 유사도와 Profile 특징 일치도를 결합합니다.

대응 방안은 검색 결과를 그대로 복사하지 않습니다. `action_plan.py`의 검토 가능한 규칙이 사용자의 명시적 답변을 우선해 피해 사실을 파생하고, 기기 격리 → 금융 피해 차단 → 인증·신원정보 보호 → 증거 보존 순서로 행동을 정합니다. 공식 대응 문서 검색은 각 행동에 맞는 근거만 붙이며 행동 종류와 순서를 바꾸지 않습니다.

분석 응답은 가장 먼저 할 행동 1개와 필요한 후속 행동을 합쳐 **최대 4개**까지 반환합니다. 각 행동은 다음 계약을 가집니다.

| 필드 | 의미 |
| --- | --- |
| `action_id` | 문구 변경에 영향받지 않는 14개 통제 행동 ID 중 하나 |
| `priority` | `now`, `next`, `check` 중 하나 |
| `steps` | 사용자가 순서대로 확인할 구체적인 단계 |
| `contacts` | 기관·전화·웹 연락처의 ID, 역할, 공식 출처를 담은 구조화 배열 |
| `contact` | 이전 클라이언트를 위해 첫 구조화 연락처에서 만든 호환 문자열 |
| `sources` | 해당 행동 주제로 제한해 검색한 공식 대응 근거 |

연락처 역할도 행동별로 분리합니다. 금전 피해 차단은 거래 금융회사 공식 고객센터와 `112`를 우선하고, `1394`는 통합 신고·상담 지원, `118`은 링크·악성 앱·기기 침해 상담, `1332`는 금융사기 예방과 사후 절차 상담에 사용합니다. 앱은 연락이나 신고를 자동 실행하지 않습니다. 공식 근거 검색이 실패해도 규칙으로 정한 행동과 검증된 연락처는 유지하고, 근거를 찾지 못했다는 상태만 명시합니다.

### 6. URL·전화번호 외부 안전성 조회

사용자 동의가 있을 때만 직접 입력값과 OCR에서 발견된 URL·전화번호를 조회합니다. 원문은 결과 화면·로그·저장소에 남기지 않고 마스킹된 값만 표시합니다.

- URL: Google Web Risk Lookup API의 알려진 악성·피싱 위협 목록 확인
- 전화번호: 공식 고객센터 번호 → 금융감독원 FINE 등록번호 → NAVER API HUB 공개 검색 순서로 확인

NAVER 결과는 공개 언급일 뿐 피해 확정 정보가 아닙니다. URL 미탐지나 검색 결과 없음도 안전을 보장하지 않으며 발신번호 위조 가능성을 안내합니다.

### 7. 결과와 피해 신고 도우미

결과 화면에서 위험도(`긴급`/`주의`/`판단 어려움`), 위험 근거, 구체적 유사 사례 흐름, 우선 대응 절차, 외부 조회 결과를 구분해 보여줍니다. 피해 흐름에서는 증거 준비 체크리스트와 복사·다운로드 가능한 신고 내용 초안도 제공합니다.

## AI·데이터 구성

| 구성 | 역할 |
| --- | --- |
| PaddleOCR | 업로드 이미지 텍스트 추출 |
| 개인정보 마스킹 | 검색·외부 조회 전 민감 정보 제거 |
| Question Bank | 필요한 질문만 선택 |
| CaseRetriever | 구조화 사례 유사도 검색 |
| 결정적 대응 규칙 | 피해 유형별 행동 선택·병합·안전 순서 결정 |
| KnowledgeRetriever | 공식 대응 절차 검색 |
| Google Web Risk / NAVER API HUB | URL·전화번호 보조 조회 |

현재 데이터:

- 공식 자료 기반 사기 사례 **40개**
- 공식 대응 문서 **30개**, 대응 청크 **69개**
- Question Bank 질문 **10개**
- FINE 기반 공식 금융기관 도메인 **3,791개**
- 공식 고객센터·사고신고 번호 **19개**

## 기술 스택

- Frontend: Next.js, React, TypeScript
- Backend: FastAPI, Python
- OCR: PaddleOCR (로컬 실행)
- 검색: 로컬 TF-IDF + 구조화 Profile·주제 메타데이터

## 프로젝트 구조

```text
frontend/                         # Next.js 웹 UI
backend/
  app/services/action_plan.py     # 피해 사실 파생, 행동 선택·병합·정렬, 근거 결합
  app/services/official_contacts.py
  app/services/                   # OCR, 분석, Question Bank, 검색, 외부 조회
  data/cases/                     # 구조화된 공식 사기 사례
  data/knowledge/                 # 공식 대응 문서·청크
  data/official_response_contacts.json
  data/questions/question_bank.json
  data/trusted_financial_domains.json
  data/official_customer_service_numbers.json
  scripts/import_fine_domains.py  # FINE 데이터 갱신
```

## 로컬 실행

터미널 1:

```bash
cd backend
set -a
source .env
set +a
uvicorn app.main:app --reload --port 8000
```

터미널 2:

```bash
cd frontend
npm run dev
```

브라우저에서 `http://localhost:3000`을 엽니다.

### 외부 조회 환경변수

API 키는 백엔드에만 설정하며 프런트엔드에 노출하지 않습니다.

```bash
cd backend
cp .env.example .env
set -a
source .env
set +a
```

```text
WEB_RISK_API_KEY=...
NAVER_API_HUB_CLIENT_ID=...
NAVER_API_HUB_CLIENT_SECRET=...
```

## 데이터 갱신과 검증

FINE 목록을 갱신하려면:

```bash
python backend/scripts/import_fine_domains.py
```

공식 대응 지식 카탈로그를 수정한 뒤에는:

```bash
cd backend
PYTHONPATH=. python scripts/validate_knowledge_catalog.py
```

전체 검증:

```bash
cd backend
python -m pytest -q

cd ../frontend
npm test -- --run
npm run typecheck
npm run build
```

### 통합 평가 벤치마크

질문 적합성, 공식 사례 검색, 위험도 판단, 대응 안내를 대표 사기 18건과 정상 6건으로 함께 평가합니다.

```bash
python benchmark/run_evaluation_benchmark.py
```

평가 방법과 기준은 [`benchmark/evaluation-benchmark.md`](benchmark/evaluation-benchmark.md), 최신 결과는 [`benchmark/evaluation-benchmark-report.md`](benchmark/evaluation-benchmark-report.md)에서 확인할 수 있습니다. 대응 행동 품질과 유사 사례 검색 품질은 별도 게이트로 계산합니다. 품질 기준 미달 시에도 JSON·Markdown 보고서를 생성하고 명령은 종료 코드 `1`을 반환합니다.

2026-08-30 기준으로 질문·위험도·대응 행동 관련 게이트는 모두 통과했습니다. 필수 행동 완전성은 24/24, 안전 중요 첫 행동 순서는 9/9, 행동별 공식 근거는 44/44, 안전 중요 연락처 역할은 50/50이며 금지 행동·금지 근거·중복·LLM 의존 위반은 0건입니다. 전체 벤치마크는 유사 사례 검색 Top-1 13/18(72.2%), Top-3 14/18(77.8%)가 각각 75%, 90% 기준에 미달해 실패 상태를 유지합니다.

## 현재 한계와 다음 작업

- 사례와 공식 고객센터 번호는 아직 모든 금융사기·금융회사를 포괄하지 않으므로, 출처 검수 후 계속 확장해야 합니다.
- 유사 사례 검색은 로컬 TF-IDF 기반이며 현재 Top-1 72.2%, Top-3 77.8%의 검색 실패를 개선해야 합니다. 이 한계는 대응 행동 게이트와 분리해 보고합니다.
- 외부 조회 결과는 보조 근거이며 안전·사기 여부를 확정하지 않습니다.
- 선택적 LLM 요약·프로필 보강·공식 사례 검색은 키가 있을 때만 동작하며, 위험도와 대응 행동을 결정하지 않습니다.
- 다음 우선순위는 유사 사례 검색 품질 개선, 사례 데이터 확장, 분석 요청 timeout, 출처 호스트 검증, UX 마감입니다.
