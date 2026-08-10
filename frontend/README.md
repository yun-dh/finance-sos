# 금융 SOS Frontend

Next.js App Router 기반 프론트엔드다. Figma Make에서 생성된 화면 흐름을 `app/page.tsx`로 이식하고, 분석이 끝나면 FastAPI를 호출한다.

## 실행

```bash
cd frontend
npm install
cp .env.example .env.local
npm run dev
```

기본 주소는 `http://localhost:3000`이며, `.env.local`의 `NEXT_PUBLIC_API_BASE_URL`로 백엔드 주소를 바꿀 수 있다.

백엔드가 실행 중이지 않아도 화면 흐름과 로컬 결과 fallback을 확인할 수 있다.

JSON과 첨부 이미지 분석 요청은 모두 15초 뒤 중단되고 결정적 로컬 fallback으로 전환된다. 성공·HTTP 오류·네트워크 오류·timeout 어느 경우에도 분석 대기 상태를 해제한다.

## 검증

```bash
npm test
npm run typecheck
npm run build
```
