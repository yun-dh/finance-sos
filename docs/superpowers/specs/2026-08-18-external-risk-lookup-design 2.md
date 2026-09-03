# 금융 SOS 외부 위험 정보 조회 설계

## 목표

사용자가 외부 조회에 동의한 경우에만 입력 자료에서 확인한 URL·전화번호를 외부 서비스에 조회한다. 조회 결과는 기존 OCR·질문 답변·공식 사례 분석과 별도의 근거로 결과 화면에 표시한다.

## 범위

### 포함

- FastAPI 서버에서 Google Web Risk Lookup API 호출
- FastAPI 서버에서 NAVER API HUB 웹 문서 검색 API 호출
- 수동 입력값과 OCR 원문에서 URL·전화번호 추출·정규화
- 동의 여부에 따른 외부 호출 차단
- 외부 조회 결과의 상태·근거·오류를 분석 응답에 포함
- 프론트 결과 화면에 URL·전화번호별 조회 결과 표시

### 제외

- 외부 사이트에 직접 접속하거나 페이지 내용을 크롤링하는 기능
- 외부 조회값 또는 원본 이미지의 저장
- NAVER 검색 결과만으로 전화번호를 사기 번호라고 확정하는 기능
- Web Risk에서 미탐지된 URL을 안전하다고 보증하는 기능
- Web Risk Update API의 로컬 위협 목록 동기화

## 제공자와 호출 방식

### Google Web Risk

- 엔드포인트: `GET https://webrisk.googleapis.com/v1/uris:search`
- 호출 단위: URL 1개당 1회
- 위협 유형: `SOCIAL_ENGINEERING`, `MALWARE`, `UNWANTED_SOFTWARE`
- 인증: `WEB_RISK_API_KEY` 환경변수
- 결과 해석:
  - `threat.threatTypes`가 있으면 `detected`
  - 빈 응답이면 `not_detected`
  - 인증·네트워크·쿼터 오류면 `unavailable`
- `not_detected`는 “현재 조회된 위협 목록에서 발견되지 않음”으로 표시한다.

### NAVER API HUB

- 엔드포인트: `GET https://naverapihub.apigw.ntruss.com/search/v1/webkr`
- 검색어: 정규화된 전화번호 1개
- 표시 결과: 상위 공개 검색 결과 최대 3개
- 인증:
  - `NAVER_API_HUB_CLIENT_ID`
  - `NAVER_API_HUB_CLIENT_SECRET`
- 결과 해석:
  - `total > 0`이면 `mentions_found`
  - `total == 0`이면 `no_public_mentions`
  - 인증·네트워크·쿼터 오류면 `unavailable`
- 결과는 “공개 검색 결과”로 표시하며, 신고 사실이나 사기 여부로 재해석하지 않는다.

## 데이터 흐름

```text
수동 입력·OCR 원문
  → URL·전화번호 추출 및 중복 제거
  → external_lookup_consent 확인
  → 동의한 경우에만 Web Risk/NAVER 호출
  → 원본은 응답·저장하지 않고 마스킹된 표시값과 결과만 반환
  → 기존 analyze_case 결과와 external_lookup 결과 병합
```

첨부 이미지의 경우 OCR 원문에서 외부 조회 대상을 추출한 뒤, 기존 응답에는 계속 마스킹된 OCR 텍스트만 반환한다. 외부 조회 서비스에 전달되는 원문 값은 메모리에서 요청 처리 중에만 사용한다.

## 응답 모델

`AnalyzeResponse`에 다음 구조를 추가한다.

```json
{
  "external_lookup": {
    "consented": true,
    "urls": [
      {
        "display_value": "https://example.com/...",
        "status": "detected",
        "threat_types": ["SOCIAL_ENGINEERING"],
        "provider": "Google Web Risk"
      }
    ],
    "phones": [
      {
        "display_value": "010-****-1234",
        "status": "mentions_found",
        "total": 2,
        "items": [
          {"title": "...", "link": "https://...", "description": "..."}
        ],
        "provider": "NAVER API HUB"
      }
    ]
  }
}
```

동의하지 않았거나 외부 조회 대상이 없으면 `consented`와 상태를 명시하고 외부 요청을 만들지 않는다. 제공자 오류가 기존 분석을 실패시키지 않도록 외부 결과는 부분 실패를 허용한다.

## 위험도 반영

- Web Risk `detected`: 기존 위험도를 최소 `caution`으로 올리고 외부 조회 신호를 추가한다.
- Web Risk `not_detected`: 위험도를 낮추지 않는다.
- NAVER `mentions_found`: 위험도를 자동으로 올리지 않고 공개 검색 근거로만 표시한다.
- 모든 결과에는 “외부 데이터는 최신·완전성을 보장하지 않는다”는 안내를 유지한다.

## 보안·개인정보 처리

- API 키는 프론트엔드에 노출하지 않고 FastAPI 환경변수로만 관리한다.
- `external_lookup_consent`가 `false`이면 외부 클라이언트를 호출하지 않는다.
- 전화번호와 URL의 원문은 로그에 기록하지 않는다.
- 결과 응답에는 전화번호를 마스킹하고 URL은 도메인 중심으로 축약한다.
- 외부 제공자의 로그·보존 정책은 우리 서비스의 미저장 정책과 별도로 고지한다.

## 테스트 계획

- URL·전화번호 추출, 정규화, 중복 제거 테스트
- Web Risk 성공·미탐지·오류 응답 파싱 테스트
- NAVER 성공·검색 결과 없음·오류 응답 파싱 테스트
- 동의하지 않은 요청에서 외부 HTTP 호출이 발생하지 않는 테스트
- 외부 API 오류가 기존 분석 결과를 깨뜨리지 않는 테스트
- FastAPI 응답 스키마 테스트
- 프론트 타입체크·빌드·결과 카드 표시 테스트

## 구현 전제

- 초기 구현은 Web Risk Lookup API로 진행한다. URL privacy를 더 줄여야 할 때 Update API로 교체할 수 있도록 제공자 클라이언트를 별도 모듈로 둔다.
- NAVER API HUB Search API는 2026년 현재의 `/search/v1/webkr`와 `X-NCP-APIGW-API-KEY-ID`, `X-NCP-APIGW-API-KEY` 헤더를 사용한다.
- 개발자는 다음 환경변수를 로컬 백엔드 실행 환경에 설정한다.

```env
WEB_RISK_API_KEY=
NAVER_API_HUB_CLIENT_ID=
NAVER_API_HUB_CLIENT_SECRET=
```
