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

`KnowledgeRetriever`는 `action_topics`·`situations` 메타데이터로 후보를 먼저 필터링한 뒤, 문자 단위 TF-IDF 유사도 75%와 주제 일치도 25%를 합산해 대응 근거를 정렬한다. 검색 품질은 `tests/fixtures/guidance_retrieval_cases.json`의 30개 사례로 평가한다. fixture에 작성한 query와 실제 `AnalyzeRequest`에서 만든 `build_guidance_query()` 결과를 각각 평가하고, 두 경로 모두 Top-1 80% 이상·Top-3 90% 이상·안전 주제 불일치 0건을 유지한다.

공식 자료를 갱신할 때는 출처 URL, 기관, 게시일·검증일과 각 청크의 단계·주제를 함께 확인한다. 실행 중 실시간 검색이나 자동 크롤링을 사용하지 않으며, 임베딩 모델·벡터 데이터베이스·LLM도 현재 범위에 없다. 기존 `KnowledgeRetriever`와 카탈로그를 확장하고, 두 번째 RAG/retriever 모듈을 만들지 않는다.

출처 URL은 HTTPS와 검토된 공식기관 exact host allowlist를 모두 통과해야 한다. URL 사용자정보, deceptive suffix host, 허용 목록 밖 host와 명시되지 않은 포트는 런타임 로더와 validator에서 거부한다.

## OCR API

`/api/ocr`와 `/api/analyze-with-attachments`는 JPG·PNG 파일을 메모리에서만 처리한다. PaddleOCR의 한국어 모바일 모델과 ONNX Runtime을 사용하고, 분석에 전달하기 전에 전화번호·계좌번호·카드번호·주민등록번호·이메일을 가린다.

첫 OCR 실행 시 모델 파일이 PaddleOCR 공식 호스트에서 로컬 캐시에 내려받아진다. 원본 이미지는 저장하지 않는다.

현재 `/api/analyze`는 답변과 OCR에서 추출한 위험 신호를 함께 사용하는 규칙 기반 분석이다. 공식 자료 검색은 기존 `KnowledgeRetriever`에 연결되어 있으며, 실행 중 웹 검색·임베딩·벡터 DB·LLM 설명 생성은 사용하지 않는다.

비슷한 사기 수법과 사례 검색은 `data/cases/*.json`의 사례 레코드를 대상으로 한다. 사례마다 사건 흐름과 구조화된 특징을 저장하며, 질문 답변·연락 경로·추가 정보·마스킹된 OCR 결과에서 만든 검색어와 특징 일치도를 함께 계산한다. TF-IDF 문자 n-gram 코사인 유사도와 특징 겹침 점수를 결합해 `CaseRetriever`가 상위 사례를 반환하고, API는 사례 ID·사건 흐름·유사한 이유·공식 출처를 함께 제공한다.

사례 카드에는 수법과 사건 흐름만 표시하고, 신고·지급정지 등 대응 문장은 별도의 대응 방안 섹션에서 제공한다. 사례 데이터가 바뀌면 `CaseRetriever.refresh()`를 호출하거나 서버를 재시작해 인덱스를 다시 만든다.
