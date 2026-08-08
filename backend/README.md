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
pytest -q
```

## OCR API

`/api/ocr`와 `/api/analyze-with-attachments`는 JPG·PNG 파일을 메모리에서만 처리한다. PaddleOCR의 한국어 모바일 모델과 ONNX Runtime을 사용하고, 분석에 전달하기 전에 전화번호·계좌번호·카드번호·주민등록번호·이메일을 가린다.

첫 OCR 실행 시 모델 파일이 PaddleOCR 공식 호스트에서 로컬 캐시에 내려받아진다. 원본 이미지는 저장하지 않는다.

현재 `/api/analyze`는 답변과 OCR에서 추출한 위험 신호를 함께 사용하는 규칙 기반 분석이다. 공식 자료 기반 RAG 검색은 연결되어 있으며, LLM 설명 생성은 이후 이 분석 서비스 뒤에 연결한다.

비슷한 사기 수법과 사례 검색은 `data/cases/*.json`의 사례 레코드를 대상으로 한다. 사례마다 사건 흐름과 구조화된 특징을 저장하며, 질문 답변·연락 경로·추가 정보·마스킹된 OCR 결과에서 만든 검색어와 특징 일치도를 함께 계산한다. TF-IDF 문자 n-gram 코사인 유사도와 특징 겹침 점수를 결합해 `CaseRetriever`가 상위 사례를 반환하고, API는 사례 ID·사건 흐름·유사한 이유·공식 출처를 함께 제공한다.

사례 카드에는 수법과 사건 흐름만 표시하고, 신고·지급정지 등 대응 문장은 별도의 대응 방안 섹션에서 제공한다. 사례 데이터가 바뀌면 `CaseRetriever.refresh()`를 호출하거나 서버를 재시작해 인덱스를 다시 만든다.
