# 공식 사례 외부 검색 Fallback 구현 계획

> 기준 설계: `docs/superpowers/specs/2026-08-28-official-case-search-fallback-design.md`  
> 브랜치: `codex/official-case-search-fallback`

## 목표

내부의 검증된 공식 사례를 먼저 검색하고, 충분히 유사한 사례가 없으며 사용자가 외부 조회에 동의한 경우에만 OpenAI Responses API의 Luna Web Search로 공식기관 자료를 추가 조회한다. 외부 결과는 유사 사례 참고용으로만 표시하며 위험도·긴급 행동·대응 순서에는 사용하지 않는다.

## 고정 결정

- 모델은 `gpt-5.6-luna`만 사용한다.
- LLM은 답변·OCR의 의미를 기존 taxonomy로 분류할 뿐, 새로운 피해 사실을 추론하지 않는다.
- 사용자 답변 > 규칙 기반 명시 추출 > LLM 분류 순서로 병합한다.
- LLM이 제안한 값은 입력에 실제로 포함된 근거 문구가 있을 때만 반영한다.
- `financial_loss`, `victim_actions`, `compromise_states`, `payment_methods`는 LLM이 보완하지 않는다.
- 외부 검색은 허용 도메인·HTTPS·출처 URL·중복·관련성 검증을 모두 통과한 1~3건만 표시한다.
- `OPENAI_API_KEY`가 없거나 API가 실패하면 기존 분석과 내부 RAG는 그대로 성공해야 한다.

## 구현 단계

### 1. LLM 입력·출력 검증 모듈을 테스트 우선으로 추가

대상:

- `backend/app/services/llm_case_profile.py` (신규)
- `backend/tests/test_llm_case_profile.py` (신규)
- 필요 시 `backend/app/services/case_profile.py`

작업:

1. `CaseProfile`의 허용 taxonomy 값을 참조해 Luna 응답 모델을 정의한다.
2. 이름·전화번호·계좌번호·URL query·인증정보를 마스킹하고, OCR은 필요한 짧은 문장만 전달한다.
3. `field`, `value`, `evidence` 형식의 JSON만 받는다.
4. 필드·값·근거 문자열을 서버에서 재검증한다.
5. LLM이 허용되지 않은 상태 필드를 채우거나 근거가 없는 값을 반환하면 폐기한다.

검증:

- 근거가 실제 입력에 없는 값은 반영되지 않는다.
- taxonomy 외 값은 반영되지 않는다.
- 규칙 기반 프로필의 값을 LLM이 삭제·변경하지 못한다.
- API 키 없음·응답 오류에서 빈 보완 프로필을 반환한다.

### 2. 내부 CaseRetriever에 보완 프로필을 주입

대상:

- `backend/app/services/retrieval.py`
- `backend/tests/test_retrieval.py`

작업:

1. `CaseRetriever.search()`가 선택적 병합 프로필을 받을 수 있게 한다.
2. 기존 `case_profile_for(request)` 결과와 검증된 LLM 보완값을 합친 결과만 profile 점수에 사용한다.
3. 기존 TF-IDF·규칙 기반 검색과 최소 점수 기준을 보존한다.

검증:

- 보완 프로필이 없으면 기존 결과가 바뀌지 않는다.
- 명시적으로 확인된 중고거래·기관 사칭 같은 신호가 관련 사례 점수에 반영된다.
- 정상 거래 무피해 예외 로직이 유지된다.

### 3. 공식기관 Web Search fallback 모듈 추가

대상:

- `backend/app/services/official_case_search.py` (신규)
- `backend/tests/test_official_case_search.py` (신규)
- `backend/.env.example` 또는 기존 환경 변수 예시 파일

작업:

1. 허용 공식기관 도메인을 한 상수/설정에만 둔다.
2. 개인정보가 없는 병합 profile로 코드가 검색어를 만든다. LLM이 자유 검색어를 만들지 않는다.
3. Responses API를 `gpt-5.6-luna`, `web_search`, `allowed_domains`로 호출한다.
4. 반환 결과의 URL을 검색 출처 목록 및 허용 host와 대조하고, 홈·검색·메뉴 URL 및 중복을 제외한다.
5. 프로필 핵심값과 제목/요약 사이의 최소 공통 신호가 없으면 제외한다.
6. 외부 결과에는 similarity 대신 `origin=external_official_search`와 검증 상태를 기록한다.

검증:

- 내부 결과가 기준 이상이면 Web Search 호출이 0회다.
- 비허용 도메인, HTTP URL, 출처 없는 URL, 중복 URL은 표시되지 않는다.
- API 오류·키 누락·시간 초과가 분석 API 오류로 전파되지 않는다.

### 4. 분석 흐름과 API 스키마 연결

대상:

- `backend/app/services/analysis.py`
- `backend/app/schemas.py`
- `backend/tests/test_analysis_api.py`

작업:

1. 분석 시작 시 규칙 프로필을 만들고 Luna 보완 프로필을 안전하게 병합한다.
2. 내부 사례 최상위 점수가 최소 기준 이상이면 내부 결과만 `SimilarCase`로 반환한다.
3. 내부 사례가 없거나 기준 미달일 때만, `external_lookup_consent=true`이면 외부 fallback을 실행한다.
4. 외부 결과가 없을 때는 빈 사례 목록을 유지해 프런트가 ‘찾지 못했어요’를 표시하게 한다.
5. 외부 결과는 위험 신호·위험도·우선 행동·공식 대응 문서 검색에 전달하지 않는다.

검증:

- 내부 결과/외부 결과/외부 실패/미동의의 응답 JSON을 각각 검증한다.
- 기존 OCR, 외부 URL·전화번호 조회, 신고 초안 흐름은 회귀하지 않는다.

### 5. 동의 문구와 유사 사례 UI 구분

대상:

- `frontend/app/page.tsx`
- `frontend/lib/api.ts`
- `frontend/lib/analysis-flow.ts`
- `frontend/tests/analysis-flow.test.ts`
- `frontend/tests/result-layout.test.ts`

작업:

1. 기존 외부 조회 동의를 URL·전화번호 확인뿐 아니라 ‘공식기관 최신 사례 보완 검색’에도 적용되도록 문구를 고친다.
2. URL·전화번호·첨부파일이 없어도 사용자가 외부 공식 사례 보완 검색에 동의할 수 있게 한다.
3. 내부 사례와 외부 공식기관 검색 사례에 서로 다른 섹션 제목·설명·출처 라벨을 표시한다.
4. 외부 결과는 ‘참고 사례’임을 명확히 하고 similarity·사건 흐름을 내부 결과처럼 가장하지 않는다.
5. 외부 검색 결과가 없으면 ‘확인 가능한 유사 공식 사례를 찾지 못했어요’를 표시한다.

검증:

- 동의/미동의 흐름이 모두 분석 화면으로 정상 진행된다.
- 외부 사례와 내부 사례 라벨이 혼동되지 않는다.
- 기존 번호·URL 안전성 조회 UI가 유지된다.

### 6. 벤치마크·회귀 검증 및 문서화

대상:

- `backend/tests/`
- `benchmark/`의 기존 평가 파일
- `README.md` (필요한 범위만)

작업:

1. 기존 24개 retrieval 평가에 외부 fallback 판단용 모의 시나리오를 추가한다.
2. 내부 정답이 있는 경우 불필요한 외부 호출이 없는지 검증한다.
3. API 키 없는 개발 환경과 mocked OpenAI 응답 환경에서 전체 테스트를 실행한다.
4. 환경 변수 설정과 외부 검색의 한계를 README에 짧게 기록한다.

최종 검증 명령:

```bash
cd backend
pytest -q

cd ../frontend
npm test
npm run build
```

## 커밋 범위

다음 파일은 사용자 파일이므로 변경·스테이징·커밋하지 않는다.

- `frontend/next-env.d.ts`
- 공모전 `.hwpx`
- 기존 `docs/create_submission_drafts.py`, `docs/submission_drafts/`
- 기존 `output/`, `tmp/`
