# 금융 SOS Backend

FastAPI 기반 분석 API 골격이다.

## 실행

```bash
cd backend
python -m pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

헬스 체크: `http://localhost:8000/health`

## 테스트

```bash
cd backend
python -m pytest -q
```

## 통합 평가 벤치마크

루트 `benchmark/evaluation_benchmark.json`의 대표 사기 18건·정상 6건을 같은 입력 흐름으로 실행해 질문 적합성, 공식 사례 검색 Top-1·Top-3, 위험도, 대응 행동·순서·근거·연락처를 평가한다.

```bash
python benchmark/run_evaluation_benchmark.py
```

결과는 `benchmark/evaluation-benchmark-report.json`과 `benchmark/evaluation-benchmark-report.md`에 생성된다. 모든 품질 기준을 만족하면 종료 코드 `0`, 기준 미달이면 `1`, fixture 검증 오류면 `2`다. 현재 기준과 시나리오 유지보수 규칙은 `benchmark/evaluation-benchmark.md`를 따른다.

이 통합 벤치마크는 아래의 `guidance_retrieval_cases.json` 30건 평가를 대체하지 않는다. 30건 평가는 대응 문서 검색기 자체를 세밀하게 검사하고, 24건 평가는 사용자 입력부터 최종 결과까지 제품 경로를 검사한다.

## 결정적 대응 행동 계획

`app/services/action_plan.py`가 대응 행동을 전담한다. `analysis.py`는 외부 조회와 위험도·신호·유사 사례를 조합한 뒤 `build_action_plan(request, external_lookup)`을 정확히 한 번 호출한다.

1. `derive_response_facts()`가 사용자의 구조화 답변을 OCR·자유문보다 우선해 금전 피해, 기기 침해, 인증·신원정보 노출, 온라인 거래 상태를 파생한다.
2. `_build_candidates()`가 14개 통제 `action_id` 중 필요한 행동을 선택하고 기기 → 금융 → 정보 노출 → 증거 순서로 정렬한다.
3. 중복 의미는 결합하고 구체 행동이 일반 행동을 대체한다. 응답은 1~4개 고유 행동으로 제한한다.
4. 각 행동의 제목·설명·단계는 검수된 템플릿에서 만들고, 행동 주제로 제한한 `KnowledgeRetriever` 결과와 공식 연락처를 결합한다.

`Action`의 필수 계약은 `action_id`, `priority`, `title`, `description`, `steps`, `contacts`, `sources`다. 기존 `contact` 문자열은 첫 `contacts` 항목에서 만든 하위 호환 필드로 유지한다.

`app/services/official_contacts.py`는 `data/official_response_contacts.json`을 엄격하게 검증한다. 거래 금융회사·112는 확인된 금전 피해의 차단·신고, 1394는 통합 상담 지원, 118은 링크·악성 앱·기기 침해, 1332는 금융사기 예방·사후 절차 상담 역할로 구분한다. 연락처 누락·중복·날짜·전화·URL 형식 오류는 시작 시 검증에서 거부한다.

RAG나 선택적 LLM은 대응 행동을 결정하지 않는다. 공식 근거 검색은 이미 선택된 행동에 출처만 붙이고, 검색 실패 시에도 행동·단계·공식 연락처를 유지한다. 선택적 Luna 요약·프로필 보강·공식 사례 웹 검색의 실패나 출력 변화도 행동 ID·순서·연락처에 영향을 주지 않는다.

집중 검증 명령:

```bash
cd backend
python -m pytest -q tests/test_action_plan.py tests/test_analysis_api.py

cd ..
python -m pytest -q benchmark/test_evaluation_benchmark.py
```

## 공식 대응 지식 카탈로그

`data/knowledge/`는 공식 기관 자료 하나당 JSON 파일 하나를 사용하고, 각 파일의 `guidance_chunks`에 자료에서 근거가 분리되는 대응 절차를 여러 개 저장한다. 현재 카탈로그는 30개 문서와 69개 청크로 구성되며, 모든 청크는 다음 13개 통제 주제 중 하나 이상을 가진다.

```text
transfer_stop, card_payment, credential_exposure, identity_exposure,
malicious_app, smishing_quishing, impersonation_verification, online_trade,
loan_fee, investment_crypto, cash_voucher, police_evidence, general_stop
```

카탈로그를 추가·수정한 뒤에는 백엔드 디렉터리에서 다음 검증을 실행한다.

```bash
cd backend
PYTHONPATH=. python scripts/validate_knowledge_catalog.py
```

`KnowledgeRetriever`는 `action_topics`·`situations` 메타데이터로 후보를 먼저 필터링한 뒤, 문자 단위 TF-IDF 유사도 75%와 주제 일치도 25%를 합산해 대응 근거를 정렬한다. 검색 품질은 `tests/fixtures/guidance_retrieval_cases.json`의 30개 사례로 평가하고, Top-1 80% 이상·Top-3 90% 이상·안전 주제 불일치 0건을 유지한다.

공식 자료를 갱신할 때는 출처 URL, 기관, 게시일·검증일과 각 청크의 단계·주제를 함께 확인한다. 실행 중 실시간 검색이나 자동 크롤링을 사용하지 않으며, 임베딩 모델·벡터 데이터베이스·LLM도 현재 범위에 없다. 기존 `KnowledgeRetriever`와 카탈로그를 확장하고, 두 번째 RAG/retriever 모듈을 만들지 않는다.

## OCR API

`/api/ocr`와 `/api/analyze-with-attachments`는 JPG·PNG 파일을 메모리에서만 처리한다. PaddleOCR의 한국어 모바일 모델과 ONNX Runtime을 사용하고, 분석에 전달하기 전에 전화번호·계좌번호·카드번호·주민등록번호·이메일을 가린다.

첫 OCR 실행 시 모델 파일이 PaddleOCR 공식 호스트에서 로컬 캐시에 내려받아진다. 원본 이미지는 저장하지 않는다.

현재 `/api/analyze`의 위험도와 대응 행동은 답변과 OCR에서 추출한 신호를 사용하는 규칙 기반 분석이다. 공식 자료 검색은 기존 `KnowledgeRetriever`에 연결된다. `OPENAI_API_KEY`가 있을 때 선택적 요약·사례 프로필 보강·공식 사례 보조 검색을 사용할 수 있지만, 그 결과는 확인된 피해 사실이나 대응 행동·순서를 생성하거나 변경하지 않는다. 키가 없거나 호출이 실패하면 규칙 기반 결과와 내부 검색만으로 정상 완료한다. 임베딩과 벡터 DB는 사용하지 않는다.

프런트의 질문 흐름에서는 업로드 직후 `/api/ocr`를 먼저 호출한다. 반환된 마스킹 텍스트는 브라우저 메모리에만 유지한 채 `/api/triage/next`의 profile 추출 입력으로 전달된다. 기관명·연락 명분·상대방의 요구처럼 OCR로 확인할 수 있는 내용은 다시 묻지 않지만, 송금·정보 전달·링크 클릭·앱 설치처럼 사용자가 실제로 한 행동은 OCR 문구만으로 확정하지 않고 반드시 직접 확인한다. OCR 요청이 실패하면 질문은 답변과 연락 경로만으로 계속 진행하며, 최종 분석에서는 기존 첨부파일 OCR 경로를 다시 사용한다.

## 외부 안전성 조회

외부 조회 동의(`external_lookup_consent: true`)가 있는 분석 요청에서만 `app.services.external_lookup`이 작동한다. 조회 대상은 직접 입력한 추가 정보와 첨부 이미지의 OCR 원문에서 추출한 URL·전화번호다.

```bash
cd backend
cp .env.example .env
set -a
source .env
set +a
```

그 다음 같은 터미널에서 FastAPI를 실행한다. 배포 환경에서는 플랫폼의 서버 환경변수 설정에 같은 값을 등록한다.

```text
WEB_RISK_API_KEY=Google Web Risk API key
NAVER_API_HUB_CLIENT_ID=NAVER API HUB client ID
NAVER_API_HUB_CLIENT_SECRET=NAVER API HUB client secret
```

- URL은 Google Web Risk Lookup API에 `SOCIAL_ENGINEERING`, `MALWARE`, `UNWANTED_SOFTWARE` 유형으로 조회한다.
- 전화번호는 NAVER API HUB 웹 검색에서 `사기 스팸 보이스피싱` 문맥의 공개 언급을 검색한다.
- Web Risk의 `detected`는 위험 신호에 반영할 수 있지만, `not_detected`는 안전 판정이 아니다.
- NAVER 검색 결과는 공개 검색 정황일 뿐 공식 피해 확정 정보가 아니다.
- 키가 없거나 API가 실패하면 원문 오류를 노출하지 않고 `unavailable` 결과를 반환한다.
- 결과에는 URL·전화번호를 마스킹한 값만 넣으며, 원문과 API 키를 저장하거나 로그로 출력하지 않는다.

두 provider 호출은 `backend/app/services/external_lookup.py`에만 둔다. 기존 OCR, `CaseRetriever`, `KnowledgeRetriever`와 별도 중복 retriever를 만들지 않는다.

### 공식 전화번호 우선 확인

전화번호는 NAVER 검색보다 먼저 로컬의 공식 목록과 대조한다.

1. `data/official_customer_service_numbers.json`: 기관 공식 고객센터·사고신고 페이지에서 검수한 대표번호
2. `data/trusted_financial_domains.json`: 금융감독원 FINE 공개 금융회사 목록에서 수집한 기관 도메인·대표번호
3. NAVER API HUB: 위 두 목록에 없는 번호의 공개 검색 언급

첫 번째 목록은 기관명·출처 URL·확인일을 함께 저장한다. 두 번째 목록은 아래 명령으로 FINE 공개 목록에서 재생성할 수 있다.

```bash
cd backend
python scripts/import_fine_domains.py
```

공식 번호로 일치해도 발신번호 위조 가능성은 남으므로, 결과 화면에서는 “공식 등록번호/고객센터 번호”와 “현재 통화의 발신자 진위”를 구분해 안내한다.

비슷한 사기 수법과 사례 검색은 `data/cases/*.json`의 사례 레코드를 대상으로 한다. 사례마다 사건 흐름과 구조화된 특징을 저장하며, 질문 답변·연락 경로·추가 정보·마스킹된 OCR 결과에서 만든 검색어와 특징 일치도를 함께 계산한다. TF-IDF 문자 n-gram 코사인 유사도와 특징 겹침 점수를 결합해 `CaseRetriever`가 상위 사례를 반환하고, API는 사례 ID·사건 흐름·유사한 이유·공식 출처를 함께 제공한다.

사례 레코드에는 기존 `features`·`flow`와 함께 `profile`을 저장한다. `data/cases/fraud_taxonomy.json`이 profile 값의 기준이며, 현재 11개 축을 사용한다.

```text
fraud_family, impersonated_entity, lure, contact_channels,
requested_actions, attack_techniques, target_assets, payment_methods,
victim_actions, compromise_states, urgency_tactics
```

`requested_actions`는 상대방이 요구한 행동, `victim_actions`는 사용자가 실제로 한 행동, `compromise_states`는 그 결과 발생한 피해 상태를 뜻한다. 사례 profile을 추가해도 기존 검색 호환성을 위해 `features`와 `flow`는 유지한다. 대응 절차와 공식 안내는 계속 `data/knowledge/`의 `guidance_chunks`에서 관리한다.

사례 카드에는 수법과 사건 흐름만 표시하고, 신고·지급정지 등 대응 문장은 별도의 대응 방안 섹션에서 제공한다. 사례 데이터가 바뀌면 `CaseRetriever.refresh()`를 호출하거나 서버를 재시작해 인덱스를 다시 만든다.

## Profile 기반 맞춤 질문

`data/questions/question_bank.json`은 LLM이 매번 새 질문을 생성하는 방식이 아니라, 검토 가능한 고정 질문과 선택지의 profile 변환 규칙을 저장한다. 각 선택지는 사용자의 답을 다음 profile 값으로 누적한다.

- `requested_actions`: 상대방이 요구한 행동
- `victim_actions`: 사용자가 실제로 한 행동
- `compromise_states`: 그 결과 확인된 피해 상태
- `impersonated_entity`, `lure`, `attack_techniques`, `urgency_tactics`: 수법 분류에 필요한 맥락

`POST /api/triage/next`에 현재 상황, 연락 경로, 답변, OCR 텍스트, `asked_question_ids`를 보내면 `question_bank.py`가 다음 순서로 질문을 고른다.

1. 금전 피해와 정보 전달 여부는 OCR 결과와 관계없이 사용자에게 한 번 확인한다.
2. 링크·QR·첨부파일·앱·온라인 거래 질문은 선택 경로, 직접 입력, OCR 또는 앞선 답변에 관련 근거가 있을 때만 연다.
3. 상대방의 요구와 사칭 주체처럼 OCR로 확인 가능한 profile 축은 다시 묻지 않는다.
4. 사용자의 실제 행동을 묻는 질문은 OCR에 관련 표현이 있어도 생략하지 않는다.
5. 현재 위험도·대응·검색에 기여하지 않는 연락 명분과 압박 방식 질문은 비활성화한다.
6. 더 물을 질문이 없으면 `triage_complete: true`를 반환한다.

프런트엔드는 이 API를 우선 사용하고, 백엔드가 실행되지 않은 개발 상황에서는 같은 관련성 규칙을 적용한 고정 질문 흐름으로 대체한다. 최종 `/api/analyze`에서도 사용자의 명시적 답변을 OCR 단어보다 우선하며, 기존 `CaseRetriever`·`KnowledgeRetriever`는 그대로 사용한다.
