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

JSON 분석 요청은 15초, 로컬 OCR을 포함한 첨부파일 분석은 초기 모델 준비 시간을 고려해 45초 뒤 중단되고 결정적 로컬 fallback으로 전환된다. 결과 화면은 위험도 근거, URL·전화번호 보조 조회, 구조화된 유사 이유와 구체적 사건 흐름, 우선순위 대응 방안과 공식 출처를 분리해 표시한다. 사례 근거가 약하면 관련 없는 카드를 채우지 않고 일치 사례가 부족하다고 안내한다.

직접 입력한 URL·전화번호와 첨부 OCR 후보는 Google Web Risk·NAVER 검색 API 보조 조회를 거친다. 사진에서 추출한 값은 직접 입력과 구분해 표시하며, 종류별 최대 3개만 조회한다. `사기가 의심돼요`에서는 외부 신호를 위험도 근거에 반영하고, `사기 당했어요`에서는 피해 후 대응 우선순위를 바꾸지 않는 보조 증거로만 표시한다. 결과 화면은 전체 OCR 원문 대신 전화번호 형태로 읽힌 후보만 보여준다.

첨부 이미지에서 전화번호가 OCR로 감지되면 피해 등록·신고 탭에 복수 후보를 표시한다. 사용자가 원본 사진과 대조해 후보를 선택하면 상대방 전화번호 입력란에 자동 입력되며, 직접 수정하거나 선택을 해제할 수 있다. 후보를 상대방 번호로 자동 분류하거나 저장하지 않는다.

검증:

```bash
npm test
npm run typecheck
npm run build
```
