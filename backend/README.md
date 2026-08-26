# 금융 SOS Backend

FastAPI 기반 분석 API 골격이다.

## 실행

```bash
cd ..
cp .env.example .env
cd backend
python -m pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

저장소 루트 `.env`에는 Google Web Risk와 NAVER 검색 API Hub 자격증명을 둔다. 이 파일은 Git에서 제외된다. `suspicious`·`victimized` 요청에서 직접 입력한 URL·전화번호와 OCR 후보를 합쳐 종류별 최대 3개를 보조 조회한다. 실패나 검색 결과 부재를 안전 판정으로 사용하지 않고, `victimized` 응답에서는 조회 결과를 지급정지·신고·증거 정리 우선순위를 바꾸는 판정으로 쓰지 않는다.

헬스 체크: `http://localhost:8000/health`

## 테스트

```bash
cd backend
python -m pytest -q
PYTHONPATH=. python scripts/validate_knowledge_catalog.py
PYTHONPATH=. python scripts/validate_case_catalog.py
PYTHONPATH=. python scripts/evaluate_quality.py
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

URL과 전화번호는 마스킹 전에 순서대로 추출·정규화·중복 제거한다. `/api/ocr`는 `url_candidates`·`phone_candidates`, 첨부 분석 응답은 `ocr_url_candidates`·`ocr_phone_candidates`로 반환한다. 전체 OCR 텍스트에서 전화번호는 계속 마스킹하며, 후보는 상대방 번호나 사기 번호라는 판정이 아니다. 분석에서는 두 상황 모두 후보를 외부 조회에 사용하고, 전화번호 피해 등록 자동 입력은 여전히 사용자가 직접 선택해야 한다.

첫 OCR 실행 시 모델 파일이 PaddleOCR 공식 호스트에서 로컬 캐시에 내려받아진다. 원본 이미지는 저장하지 않는다.

현재 `/api/analyze`는 답변과 OCR에서 추출한 위험 신호를 함께 사용하는 규칙 기반 분석이다. 공식 자료 검색은 기존 `KnowledgeRetriever`에 연결되어 있으며, 실행 중 웹 검색·임베딩·벡터 DB·LLM 설명 생성은 사용하지 않는다.

비슷한 사기 수법과 사례 검색은 `data/cases/*.json`의 사례 레코드를 대상으로 한다. 사례마다 출처·게시일·검증일과 사건 흐름, 접촉 경로·사칭 대상·유인 수법·요구 행동·피해 결과 프로필을 저장한다. `CaseRetriever`는 텍스트 20%, 기존 특징 20%, 구조화 프로필 60%를 결합하며, 고신뢰 특징이 없으면 관련 없는 사례를 반환하지 않는다. API는 사례 ID·사건 흐름·구조화된 일치 이유·공식 출처를 함께 제공한다.

사례 카드에는 수법과 사건 흐름만 표시하고, 신고·지급정지 등 대응 문장은 별도의 대응 방안 섹션에서 제공한다. 사례 데이터가 바뀌면 `CaseRetriever.refresh()`를 호출하거나 서버를 재시작해 인덱스를 다시 만든다.

`tests/fixtures/analysis_benchmark_cases.json`은 대표 사기 13건과 정상 3건의 고정 회귀 세트다. `scripts/evaluate_quality.py`는 실제 분석 요청 경로의 위험도·사례 Top-k·행동 출처와 기존 수동 검색어 진단을 구분해 출력한다. 표본이 작고 수동 설계되었으므로 일반화 성능의 증거가 아니라 회귀 방지 게이트로 사용한다.
