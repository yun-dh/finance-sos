# 금융 SOS

금융사기 의심 또는 피해 상황을 정리하고, 사용자가 먼저 해야 할 대응을 안내하는 서비스 프로토타입이다.

## 프로젝트 구조

```text
금융 SOS 웹사이트 디자인/  # Figma Make 원본 Vite React 산출물
frontend/                  # Next.js + React + TypeScript
backend/                   # FastAPI + Python
```

## 로컬 실행

터미널 1:

```bash
cd backend
python -m pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

터미널 2:

```bash
cd frontend
npm install
cp .env.example .env.local
npm run dev
```

현재 백엔드는 화면 연결을 위한 더미 분석 API다. OCR·개인정보 마스킹·RAG·LLM은 다음 구현 단계에서 교체한다.
