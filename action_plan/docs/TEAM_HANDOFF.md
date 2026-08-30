# 금융 SOS 팀 인수인계

> 기준일: 2026-08-30
>
> 이 문서는 현재 `feature/prioritized-response-actions` 브랜치의 구현과 검증 결과를 기준으로 한다. 기준 커밋은 `main@eccd917`, 최신 기능 커밋은 `8d4dcf7`이다.

## 1. 빠른 현황

- 금융 SOS는 혼란스러운 자료를 상담 가능한 구조로 정리하고, 피해 유형에 맞는 우선 대응 행동과 공식 근거를 보여주는 프로토타입이다.
- 대응 방안은 RAG 결과를 그대로 사용하지 않는다. 검토 가능한 규칙이 행동 ID와 순서를 결정하고, RAG는 이미 정해진 행동에 공식 근거만 연결한다.
- 한 응답은 가장 먼저 할 행동 1개와 필요한 후속 행동을 합쳐 1~4개의 고유 `action_id`를 반환한다.
- 사용자의 명시적 답변이 OCR·자유문보다 우선한다. “송금 완료” 같은 OCR 문구만으로 실제 송금 피해를 확정하지 않는다.
- 공식 연락처는 9개 ID의 로컬 레지스트리로 검증한다. 거래 금융회사·112의 긴급 역할과 1394·118·1332의 상담 역할을 구분한다.
- 앱은 지급정지, 신고, 카드 정지, 계정 변경을 자동 실행하지 않는다. 사용자가 공식 채널에서 직접 조치를 시작하도록 준비한다.
- 백엔드 전체 테스트는 207개 통과, 프런트 테스트는 39개 통과, TypeScript 검사와 production build도 통과했다.
- 24개 통합 벤치마크에서 질문 24/24, 위험도 24/24, 필수 행동 24/24, 안전 중요 첫 행동 9/9, 공식 근거 44/44, 안전 중요 연락처 역할 50/50을 충족했다.
- 전체 벤치마크는 유사 사례 검색 Top-1 13/18(72.2%), Top-3 14/18(77.8%)가 각각 75%, 90% 기준에 미달해 종료 코드 1을 유지한다.

## 2. 서비스 경계

금융 SOS가 하는 일:

1. 사용자가 선택한 연락 경로와 자료를 정리한다.
2. 이미지 OCR 후 전화번호·계좌번호·카드번호·주민등록번호·이메일을 마스킹한다.
3. 검토 가능한 Question Bank로 필요한 사실만 묻는다.
4. 규칙으로 위험 신호·위험도와 피해 유형별 대응 행동을 만든다.
5. 내부 공식 사례와 공식 대응 문서에서 비교 사례·행동별 근거를 찾는다.
6. 신고·상담에 필요한 증거와 사실관계를 사용자가 준비하도록 돕는다.

금융 SOS가 하지 않는 일:

- 사기 여부의 법적·최종 확정
- 자동 지급정지·카드 정지·경찰 신고·기관 상담 연결
- OCR·LLM·검색 결과만으로 송금 완료, 정보 노출, 기기 침해를 확정
- 외부 검색 결과로 위험도나 대응 행동·순서를 변경
- 사용자 원본 이미지나 분석 이력의 영구 저장

금전 피해가 확인되면 거래 금융회사 공식 고객센터와 112를 우선 안내한다. 1394는 통합 신고·상담 지원, 118은 스미싱·악성 앱·인터넷 침해 상담, 1332는 금융사기 예방과 사후 절차 상담에 사용한다.

## 3. 사용자 흐름

```text
상황 선택
  → 연락 경로와 선택 자료 입력
  → OCR 및 개인정보 마스킹
  → 조건부 질문
  → 위험도·신호와 유사 사례 분석
  → 결정적 대응 행동 계획 생성
  → 행동별 공식 근거·연락처 결합
  → 가장 먼저 / 바로 이어서 / 확인·준비 순서로 표시
  → 피해 흐름이면 신고 자료 초안 준비
```

결과 화면은 대응 행동을 외부 조회와 유사 사례보다 먼저 보여준다. 첫 행동은 펼쳐진 상태로 표시하고, 후속 행동은 서버 배열 순서를 보존한다. 분석 API가 실패하면 개인화 결과인 것처럼 꾸미지 않고 공통 안전 안내와 재시도 경로를 표시한다.

## 4. 대응 행동 설계

### 결정 경계

`backend/app/services/action_plan.py`가 다음 책임을 가진다.

- `derive_response_facts(request, external_lookup)`: 명시적 답변 우선으로 금전 피해, 기기 침해, 인증·신원정보 노출, 디지털 행동, 선입금 요구, 사칭, 온라인 거래 상태를 파생한다.
- `_build_candidates()`: 14개 통제 행동 중 필요한 후보를 고르고 병합·정렬한다.
- `build_action_plan(request, external_lookup)`: 검수된 템플릿, 구조화 연락처, 행동별 공식 근거를 결합해 1~4개 `Action`을 만든다.

기본 안전 순서는 기기 격리 → 금융 피해 차단 → 인증·신원정보 보호 → 증거 보존이다. 의미가 겹치면 다음처럼 병합한다.

- 인증정보와 신원정보가 함께 노출되면 `protect_credentials_and_identity`
- 둘 이상의 금융 수단 피해가 확인되면 `secure_multiple_financial_channels`
- 온라인 거래에서 결제 피해가 확인되면 금융 차단 뒤 `handle_online_trade_case`
- 기기 침해가 확인되면 단순 링크 중단 대신 `isolate_compromised_device`
- 구체 행동이 하나라도 있으면 `general_safe_verification`을 제거
- 확인된 금전 피해가 있으면 미지급 선입금 요구용 `stop_suspicious_payment_request`를 추가하지 않음

### API 행동 계약

각 `actions[]` 항목은 다음 필드를 가진다.

| 필드 | 계약 |
| --- | --- |
| `action_id` | 14개 통제 ID 중 하나, 필수 |
| `priority` | `now`, `next`, `check` 중 하나 |
| `title`, `description` | 검수된 템플릿에서 생성 |
| `steps` | 비어 있지 않은 실행 단계 배열 |
| `contacts` | 검증된 연락처 객체 배열 |
| `contact` | 첫 구조화 연락처에서 만든 레거시 문자열 |
| `sources` | 해당 행동 주제에 한정된 공식 근거, 검색 실패 시 빈 배열 가능 |

프런트엔드는 별도의 피해 유형 플래너를 만들지 않는다. 백엔드의 행동 ID·배열 순서를 그대로 표시하고, API 실패 때만 개인화되지 않은 공통 안전 안내를 사용한다.

## 5. RAG·LLM 안전 경계

`CaseRetriever`는 비슷한 공식 사례를 찾고, `KnowledgeRetriever`는 행동별 공식 대응 근거를 찾는다. 둘은 역할이 다르다.

- 유사 사례는 수법 비교용이며 사기 확정이나 대응 행동 결정에 쓰지 않는다.
- 대응 문서 검색은 후보 행동의 허용 주제만 검색한다. 특정 주제 검색이 실패해도 `general_stop` 문서를 대신 붙이지 않는다.
- 대응 근거가 없거나 검색 예외가 나도 행동·단계·검증된 연락처를 유지한다.
- 선택적 Luna 요약·프로필 보강·공식 사례 웹 검색은 마스킹된 정보만 사용하며, 확인된 피해 사실과 행동 ID·순서·연락처를 바꾸지 않는다.
- `OPENAI_API_KEY`가 없거나 LLM 호출이 실패해도 규칙 기반 분석과 내부 검색은 완료된다.

## 6. 시스템 구조

```text
frontend/app/page.tsx
  → frontend/lib/api.ts::requestAnalysis()
  → /api/analyze 또는 /api/analyze-with-attachments
  → backend/app/main.py
  → OCRService.extract_text() 및 mask_sensitive_data()  # 첨부가 있을 때
  → analyze_case()
       ├─ 위험 신호·위험도 규칙
       ├─ CaseRetriever.search()
       ├─ 선택적 외부 안전성 조회·공식 사례 보조 검색
       └─ build_action_plan()
            ├─ derive_response_facts()
            ├─ _build_candidates()
            ├─ official_contacts.py
            └─ KnowledgeRetriever.search()  # 행동별 근거만
  → AnalyzeResponse
  → frontend/lib/action-plan.ts 그룹화
  → 결과 화면
```

재사용해야 할 진입점:

| 목적 | 기존 진입점 |
| --- | --- |
| OCR | `backend/app/services/ocr.py::OCRService` |
| 마스킹 | `mask_sensitive_data()` |
| 질문 | `backend/app/services/question_bank.py` |
| 유사 사례 | `CaseRetriever` |
| 공식 대응 근거 | `KnowledgeRetriever` |
| 대응 행동 | `action_plan.py::build_action_plan()` |
| 공식 연락처 | `official_contacts.py`와 `official_response_contacts.json` |
| 분석 조합 | `analysis.py::analyze_case()` |
| 프런트 API | `frontend/lib/api.ts::requestAnalysis()` |

같은 책임의 두 번째 RAG, OCR, 위험도 엔진, 대응 플래너, 분석 endpoint를 만들지 않는다.

## 7. 데이터 유지보수

### 공식 대응 문서

`backend/data/knowledge/`는 현재 30개 공식 문서와 69개 행동 청크를 관리한다. 모든 청크는 다음 13개 주제 중 하나 이상을 가진다.

```text
transfer_stop, card_payment, credential_exposure, identity_exposure,
malicious_app, smishing_quishing, impersonation_verification, online_trade,
loan_fee, investment_crypto, cash_voucher, police_evidence, general_stop
```

새 문서는 기관·원문 URL·검증일과 각 청크의 주제·상황·단계가 확인돼야 한다. 뉴스·블로그·커뮤니티 내용을 대응 절차 근거로 추가하지 않는다.

### 공식 대응 연락처

`backend/data/official_response_contacts.json`은 다음 9개 ID만 관리한다.

```text
transaction_financial_company, police_112, integrated_1394, kisa_118,
fss_1332, ecrm, fine_privacy_exposure, payinfo_account_stop, msafer
```

ID, 종류, 표시명, 값, 역할, 링크, 공식 출처, 검증일을 모두 검토한다. 1394를 거래 금융회사나 112의 긴급 역할로 표현하지 않고, 1332를 긴급 신고 번호로 표현하지 않는다.

## 8. 구현 커밋 순서

기준 `main@eccd917` 위에 다음 순서로 구현했다.

1. `2bf0cf3 fix: restore top-level benchmark runner`
2. `6d00692 feat: add validated official response contacts`
3. `5e0ec76 feat: derive deterministic response facts`
4. `b34caf3 feat: compose prioritized action candidates`
5. `de61324 feat: return prioritized multi-action response plans`
6. `512a11e fix: isolate action sources and planner failures`
7. `758c08b feat: add frontend action plan contracts`
8. `24f17c7 feat: present prioritized response actions`
9. `9e99f2e feat: score multi-action response quality`
10. `8d4dcf7 test: cover prioritized response action scenarios`

## 9. 검증 기준과 현재 결과

### 전체 검증

```powershell
cd backend
..\.venv\Scripts\python.exe -m pytest -q --basetemp=.pytest-review-run

cd ..\frontend
npm test -- --run
npm run typecheck
npm run build

cd ..
.\.venv\Scripts\python.exe benchmark\run_evaluation_benchmark.py
```

2026-08-30 검증 결과:

- 백엔드: 207 passed, Starlette/httpx deprecation warning 1개
- 프런트: 39 passed
- TypeScript: 통과
- Next.js production build: 통과
- 질문 적합성: 24/24, 안전 중요 질문 누락 0
- 위험도: 24/24, 긴급 누락·정상 과대판정 0
- 필수 행동: 24/24
- 안전 중요 행동: 9/9
- 안전 중요 첫 행동: 9/9
- 금지 행동·금지 근거 주제: 각각 0
- 행동별 공식 근거: 44/44
- 안전 중요 연락처 역할: 50/50
- 행동 개수·중복 위반: 0
- LLM 독립 대응 서명: 24/24
- 유사 사례 검색: Top-1 13/18, Top-3 14/18
- 벤치마크 전체: 실패, 종료 코드 1. 실패 사유는 검색 Top-1·Top-3 게이트뿐이다.

상세 결과는 `benchmark/evaluation-benchmark-report.md`와 JSON 보고서를 확인한다. 검색 실패를 숨기기 위해 게이트를 낮추거나 관련 없는 사례를 정답으로 추가하지 않는다.

## 10. 남은 우선 작업

### P0-1. 유사 사례 검색 품질

현재 Top-1 72.2%, Top-3 77.8%다. 대응 행동 품질과 별개로 `CaseRetriever`의 production 입력 검색을 개선해야 한다. 실패 시나리오의 공식 원문·프로필·질의를 각각 검토하고, 현재 출력에 맞춰 정답을 바꾸지 않는다.

### P0-2. 분석 요청 timeout

`frontend/lib/api.ts`의 JSON·multipart 분석 요청에 명시적인 15초 timeout이 없다. 성공·HTTP 오류·네트워크 오류·중단 모든 분기에서 pending을 해제하고 공통 안전 오류 화면으로 이동하는 계약 테스트가 필요하다.

### P0-3. 공식 출처 exact host 검증

`knowledge_catalog.py`에 검토된 공식기관 exact host 허용 목록과 URL 사용자정보 차단을 추가해야 한다. 접미사만 비슷한 위장 호스트를 거부하고 현재 공식 문서 URL은 모두 통과해야 한다.

### P0-4. 온라인 거래 위험도 세분 검증

대표 쇼핑 피해와 플랫폼 밖 요구는 통합 벤치마크에 포함돼 있지만, `payment_sent`, `delivery_missing`, `seller_disappeared`, `seller_off_platform` 각각의 독립 API·프런트 fallback 위험도 계약을 추가 검토한다.

## 11. 작업 체크리스트

```text
[ ] README.md, backend/README.md, docs/TEAM_HANDOFF.md를 먼저 읽는다.
[ ] git status --short --branch와 작업 브랜치를 확인한다.
[ ] action_plan.py, analysis.py, schemas.py, api.ts의 현재 계약을 확인한다.
[ ] 기능 변경은 실패하는 테스트로 기대 행동을 먼저 고정한다.
[ ] 행동을 제목이 아니라 action_id로 검증한다.
[ ] OCR·자유문이 명시적 no-loss/no-exposure 답변을 뒤집지 않는지 확인한다.
[ ] 거래 금융회사·112와 1394·118·1332의 역할을 섞지 않는다.
[ ] 검색·LLM 실패가 행동 ID·순서·연락처를 바꾸지 않는지 확인한다.
[ ] 전체 백엔드·프런트·타입·빌드·벤치마크를 새로 실행한다.
[ ] 생성 파일·캐시·node_modules·사용자 자료를 커밋하지 않는다.
```

## 12. 결론

현재 구현은 “전문가에게 상담하세요” 한 문장 대신, 사용자의 확인된 피해 유형을 상담 가능한 형태로 정리하고 가장 먼저 해야 할 행동과 후속 조치·공식 연락처·근거를 최대 4개까지 제공한다. 대응 행동은 결정적 규칙과 검수된 레지스트리에 의해 유지되며, RAG와 선택적 LLM은 그 계획을 변경할 수 없다.

다음 개발의 우선순위는 새 대응 플래너를 만드는 일이 아니라 유사 사례 검색 게이트를 회복하고, 분석 timeout과 출처 호스트 검증을 보완하는 것이다.
