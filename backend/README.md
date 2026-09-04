# 금융 SOS Backend

FastAPI 기반 분석 API 골격이다.

## 실행

```bash
cd backend
python -m pip install -r requirements.txt
python scripts/run_dev.py
```

개발 서버 실행기는 프로세스 환경변수를 가장 먼저 사용하고, `backend/.env`, 저장소 루트 `.env` 순서로 빠진 값을 보충한다. 현재처럼 OpenAI 키와 NAVER 키가 두 파일에 나뉘어 있어도 두 provider가 함께 연결되며 키 값은 출력하지 않는다. 배포 환경에서는 파일 대신 플랫폼 환경변수를 사용한다.

헬스 체크: `http://localhost:8000/health`

KISA 공식 Word 신고서를 PDF로 저장하는 기능은 서버의 LibreOffice를 사용한다. 로컬에서는 LibreOffice를 설치하고, 배포용 Docker 이미지에도 LibreOffice와 한국어 글꼴을 포함해야 한다. 실행 파일을 자동으로 찾지 못하면 `LIBREOFFICE_BINARY`에 `soffice`의 절대 경로를 지정한다. 업로드된 Word 문서와 변환 파일은 임시 디렉터리에서 처리한 뒤 즉시 삭제한다.

## 테스트

```bash
cd backend
python -m pytest -q
```

## 통합 평가 벤치마크

`tests/fixtures/evaluation_benchmark.json`의 대표 사기 18건·정상 6건을 같은 입력 흐름으로 실행해 질문 적합성, 공식 사례 검색 Top-1·Top-3, 위험도, 대응 안내를 평가한다.

```bash
cd backend
python scripts/run_evaluation_benchmark.py
```

결과는 `../docs/evaluation-benchmark-report.json`과 `../docs/evaluation-benchmark-report.md`에 생성된다. 모든 품질 기준을 만족하면 종료 코드 `0`, 기준 미달이면 `1`, fixture 검증 오류면 `2`다. 현재 기준과 시나리오 유지보수 규칙은 `../docs/evaluation-benchmark.md`를 따른다.

이 통합 벤치마크는 아래의 `guidance_retrieval_cases.json` 30건 평가를 대체하지 않는다. 30건 평가는 대응 문서 검색기 자체를 세밀하게 검사하고, 24건 평가는 사용자 입력부터 최종 결과까지 제품 경로를 검사한다.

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

OCR 모델은 기본적으로 `~/.cache/finance-sos-paddlex`에 저장되어 서버 재시작이나 `git pull` 이후에도 다시 받지 않는다. 다른 영구 경로를 사용하려면 `FINANCE_SOS_OCR_CACHE_DIR` 환경변수로 지정한다. 다운로드가 중단되어 모델 폴더만 남은 경우에는 다음 OCR 초기화 때 해당 빈 폴더를 자동으로 정리하고 다시 받는다.

현재 `/api/analyze`는 답변과 OCR에서 추출한 위험 신호를 함께 사용하는 규칙 기반 분석이다. 공식 자료 검색은 기존 `KnowledgeRetriever`에 연결되어 있으며, 실행 중 웹 검색·임베딩·벡터 DB·LLM 설명 생성은 사용하지 않는다.

프런트의 질문 흐름에서는 업로드 직후 `/api/ocr`를 먼저 호출한다. 반환된 마스킹 텍스트는 브라우저 메모리에만 유지한 채 `/api/triage/next`의 profile 추출 입력으로 전달된다. 기관명·연락 명분·상대방의 요구처럼 OCR로 확인할 수 있는 내용은 다시 묻지 않지만, 송금·정보 전달·링크 클릭·앱 설치처럼 사용자가 실제로 한 행동은 OCR 문구만으로 확정하지 않고 반드시 직접 확인한다. OCR 요청이 실패하면 질문은 답변과 연락 경로만으로 계속 진행하며, 최종 분석에서는 기존 첨부파일 OCR 경로를 다시 사용한다.

이체 화면은 계좌번호·은행·금액·일시·받는 사람을 같은 이미지의 인접 문맥 기준으로 묶어 검토 후보로 반환한다. 후보는 자동 확정하지 않으며, 사용자가 하나를 선택한 뒤에만 신고 폼에 반영된다. 여러 이미지 중 일부 OCR이 실패해도 성공한 이미지의 결과와 수동 입력 경로는 유지한다.

## 피해 신고·구제 멀티 라우팅

첨부 분석은 `OCR → app/services/case_facts.py → app/services/routing.py` 순서로 실행된다. `CaseFacts`는 증거 ID, 자료 유형, 날짜·전화번호·URL·계좌, 거래·메시지·소비자 거래, 보안·개인정보 지표, 출처별 confidence와 확인 필요 필드를 한 번만 정리하는 내부 기준 구조다. 동일한 이체 후보는 은행·계좌·금액·일시·상대방 조합으로 병합하고, 낮은 confidence 값은 기관별 초안에 `(확인 필요)`로 남긴다.

`/api/analyze`와 `/api/analyze-with-attachments`는 기존 분석·행동 계획과 함께 `case_facts`, `routing_analysis`, `route_drafts`를 반환한다. 대응 안내용 라우팅은 아래 고정 routeId를 여러 개 동시에 활성화할 수 있다.

```text
ECRM, KISA_PRIVACY, KISA_SECURITY, KISA_CALLER_ID_SPOOFING,
KISA_SPAM, VOICE_PHISHING_1394, FINANCIAL_PAYMENT_STOP
```

OpenAI 키가 서버에 있을 때만 `RoutingAnalyzer`가 Responses API의 JSON Schema 출력을 보조한다. 모델은 마스킹·축약된 CaseFacts만 받고, 허용되지 않은 기관을 만들거나 규칙상 비활성 route를 켤 수 없다. 호출 실패·키 없음은 같은 규칙 분석으로 계속 동작한다. 키는 `backend/.env` 또는 서버 환경변수에만 둔다.

`route_drafts`와 신고 초안 화면에는 금융사기 피해자가 실제 온라인 접수 양식에 활용할 수 있는 `ECRM`, `KISA_PRIVACY`만 포함한다. `KISA_PRIVACY`는 개인정보처리자로부터 권리 또는 이익을 침해받은 개인의 신고·상담 경로이며, 사업자·공공기관의 개인정보 유출 의무 신고와는 다르다. 만 14세 기준은 별도 route로 나누지 않고 KISA 공식 화면에서 연령에 맞는 신청 절차를 선택하도록 안내한다. 전화·즉시 조치 또는 제보 성격의 금융회사 지급정지, 1394, KISA 침해사고·발신번호 거짓표시·불법스팸은 대응 안내에는 남지만 신고 초안 선택지에서는 제외한다. 기관별 자동 제출 API는 사용하지 않으며, UI는 자료 초안을 복사하고 공식 온라인 신고 화면을 여는 단계까지만 지원한다.

공식 출처와 확인일은 `data/official_routing_sources.json`에 모아 둔다. 현재 기준은 ECRM, KISA 118, 피싱안심SOS 1394 및 통신사기피해환급법 원문을 기준으로 확인했다. 일반 소비자 상품·환불 분쟁은 이 금융 피해 라우팅 범위에서 제외한다.

## ECRM 신고 초안 API

`POST /api/report-draft`는 질문 답변, 직접 입력한 설명, 사용자가 선택한 OCR 이체 후보를 `gpt-5.6-luna`로 항목별 정리한다. 모델에는 민감정보가 대체 표시된 사실 항목과 허용된 사실 ID만 전달하고, 최종 값은 서버가 원래 입력값으로 렌더링한다. 모델이 반환한 임의 ID나 허용되지 않은 섹션은 버리므로 입력에 없던 계좌·금액·날짜·이름이 초안에 들어갈 수 없다.

`OPENAI_API_KEY`가 없거나 호출·응답 파싱이 실패하면 같은 사실 항목을 규칙 기반으로 정리해 반환한다. 두 경우 모두 프런트의 개괄식 입력란은 사용자가 계속 수정할 수 있다. 키는 `backend/.env` 또는 서버 환경변수에만 두고 프런트 환경변수에는 넣지 않는다.

## 외부 안전성 조회

외부 조회 동의(`external_lookup_consent: true`)가 있는 분석 요청에서만 `app.services.external_lookup`이 작동한다. 조회 대상은 직접 입력한 추가 정보와 첨부 이미지의 OCR 원문에서 추출한 URL·전화번호다.

```bash
cd backend
cp .env.example .env
set -a
source .env
set +a
```

그 다음 `python scripts/run_dev.py`로 FastAPI를 실행한다. 저장소 루트 `.env`에 값이 이미 있다면 키를 복사하지 않아도 실행기가 불러온다. 배포 환경에서는 플랫폼의 서버 환경변수 설정에 같은 값을 등록한다.

```text
WEB_RISK_API_KEY=Google Web Risk API key
NAVER_API_HUB_CLIENT_ID=NAVER API HUB client ID
NAVER_API_HUB_CLIENT_SECRET=NAVER API HUB client secret
```

- URL은 Google Web Risk Lookup API에 `SOCIAL_ENGINEERING`, `MALWARE`, `UNWANTED_SOFTWARE` 유형으로 조회한다.
- 전화번호는 NAVER API HUB 웹 검색에서 `사기 스팸 보이스피싱` 문맥의 공개 언급을 검색한다.
- OCR 이체내역의 업체명 형태 예금주는 외부 조회 동의가 있을 때 NAVER API HUB에서 공식 홈페이지를 확인한다. 알려진 공식 도메인이 명확히 일치하는 업체만 후보에서 제외하며, 결과가 없거나 불명확하거나 조회가 실패한 이름은 사용자가 검토할 후보로 남긴다.
- Web Risk의 `detected`는 위험 신호에 반영할 수 있지만, `not_detected`는 안전 판정이 아니다.
- NAVER 검색 결과는 공개 검색 정황일 뿐 공식 피해 확정 정보가 아니다.
- 키가 없거나 API가 실패하면 원문 오류를 노출하지 않고 `unavailable` 결과를 반환한다.
- 결과에는 URL·전화번호를 마스킹한 값만 넣으며, 원문과 API 키를 저장하거나 로그로 출력하지 않는다.

### 은행 후보·금융회사 연락처 API

- `POST /api/bank-candidates`: 사용자가 입력한 계좌번호에서 검토용 은행 후보를 반환한다. OpenAI를 사용할 때도 전체 계좌번호 대신 자리수·구분 형식·앞 3자리만 전송하며, 계좌번호만으로 은행을 확정하지 않는다. 키가 없거나 호출에 실패하면 규칙 기반 후보를 반환한다.
- `POST /api/institution-contact`: 로컬 검수 목록을 먼저 확인하고, 목록에 없을 때만 동의된 NAVER API HUB 검색을 사용해 기관 연락처 후보를 반환한다. 확인되지 않은 번호는 `unavailable`로 표시하고 공식 홈페이지 재확인을 안내한다.
- `WEB_RISK_API_KEY`는 기존 URL 위험성 확인용 Google Web Risk API에, `NAVER_API_HUB_CLIENT_ID`·`NAVER_API_HUB_CLIENT_SECRET`은 공개 검색·기관 확인용 NAVER API HUB에 사용한다.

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
