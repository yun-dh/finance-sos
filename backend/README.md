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

현재 `/api/analyze`는 고정된 더미 분석을 반환한다. 다음 단계에서 개인정보 마스킹 후 PaddleOCR, 사례 검색(RAG), LLM 분석 모듈을 `app/services/analysis.py`의 경계 뒤에 연결한다.
