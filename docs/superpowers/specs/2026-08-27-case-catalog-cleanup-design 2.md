# Official Case Catalog Cleanup Design

**Date:** 2026-08-27

## Goal

정확한 공식 원문이 직접 뒷받침하는 독립 사례만 검색 카탈로그에 남기고, 의미상 중복·과도한 원문 분할·출처 불일치·주의보의 피해사례 오표기를 제거한다. 정제가 끝난 뒤 현재 약한 8개 영역을 공식 원문 기반 사례로 보완한다.

## Scope and Order

작업은 아래 순서를 지킨다.

1. 확실한 의미 중복 2쌍 병합
2. 출처 불일치·미확인 16개 교체 또는 격리
3. 주의보와 실제 피해 사례를 구분하고 `victim_actions` 정정
4. 게시일이 표시되지 않는 ECRM 사례 2개의 날짜 모델 수정
5. 부족한 8개 영역을 공식 원문으로 추가 수집

## Acceptance Rules

사례는 공식기관 원문에서 다음 관찰 요소 중 최소 3개가 직접 확인될 때 검색 카탈로그에 남길 수 있다.

- 접촉 경로
- 사칭 대상
- 미끼
- 요구 행동
- 공격 기술
- 결제·이체 방식
- 피해 또는 탈취 흐름

검색 결과 요약, 뉴스, 블로그, 커뮤니티, 공식 페이지의 제목만으로 세부 흐름을 만들지 않는다. 공식 원문이 여러 수법을 나열한 경우 서로 독립된 공격 흐름만 분리하며, 한 수법의 단계나 표현만 달리해 여러 사례로 만들지 않는다.

## Data Model

활성 사례에는 다음 근거 필드를 추가한다.

- `evidence_type`: `observed_incident`, `official_warning`, `crime_definition` 중 하나
- `evidence_summary`: 원문에서 직접 확인한 공격 흐름의 짧은 요약
- `verification_status`: 활성 사례는 `verified`만 허용
- `verified_at`: 검증일 `YYYY-MM-DD`

`official_warning`은 원문이 실제 피해자의 행동을 서술하지 않는 한 `profile.victim_actions`를 빈 목록으로 둔다. 공격자가 요구하거나 유도한 행동은 `requested_actions`에만 기록한다. 실제 피해·감염·탈취가 확인되지 않은 상태를 `compromise_states`에 단정적으로 기록하지 않는다.

게시일이 공식 페이지에 표시되지 않은 경우 `published_at`은 `null`로 저장하고 `retrieved_at`에 확인일을 기록한다. 검증기는 `published_at`의 문자열 날짜 또는 `null + retrieved_at` 조합을 허용하며, 임의 날짜 입력을 금지한다.

## Duplicate and Split Policy

확실한 중복 2쌍은 다음 기준으로 하나만 남긴다.

- 동일 공식 원문
- 동일한 사칭 대상·미끼·요구 행동
- 공격 흐름의 핵심 단계가 동일

병합 시 더 구체적이고 원문에 가까운 제목·요약·흐름을 남기고, 두 레코드의 정당한 검색 특징은 중복 없이 합친다. 삭제된 ID는 테스트의 retired ID 목록에 기록해 재등장하지 않게 한다.

하나의 원문에서 여러 사례가 나온 경우 각 사례가 독립적인 미끼와 요구 행동을 갖는지 확인한다. 그렇지 않으면 원문 수준의 하나의 사례로 합친다.

## Source Mismatch and Quarantine

기존 감사에서 출처 불일치 또는 첨부 확인이 필요하다고 분류된 사례는 공식 원문을 다시 확인한다.

- 정확히 일치하는 공식 원문을 찾으면 출처·요약·흐름·프로필을 그 원문 범위로 교체한다.
- 일치하는 원문을 찾지 못하면 `backend/data/case_quarantine/unverified_cases.json`으로 이동한다.
- 격리 사례는 활성 `backend/data/cases/*.json` 검색 대상과 커버리지 집계에서 제외한다.
- 격리 레코드에는 `quarantine_reason`, `previous_source_url`, `reviewed_at`을 기록한다.

사례 수를 유지하기 위한 추정, 서로 다른 공식 자료의 조합, 세부 흐름 생성은 허용하지 않는다.

## Missing Coverage Expansion

정제 후 다음 영역에 대해 각 1개 이상의 독립 사례를 추가한다.

1. 구인·아르바이트 위장 대포통장 또는 현금수거책 모집
2. 전세·월세·보증금·허위 매물 사기
3. 불법사금융·대리입금·불법 추심
4. 피해금 환급·수사비·변호사비를 요구하는 2차 사기
5. 소상공인·기업 대상 거래처 이메일 탈취 또는 입금계좌 변경
6. 딥페이크 영상·AI 음성을 이용한 투자 또는 가족 사칭
7. 휴대전화 소액결제·유심 탈취·계정복구 사기
8. 로맨스 스캠의 독립 세부 유형

공식 원문에서 최소 3개 관찰 요소를 확인하지 못한 영역은 사례를 만들지 않고, 수집 실패와 확인한 공식 검색 범위를 감사 문서에 남긴다.

## Validation and Tests

자동 검증은 다음을 보장해야 한다.

- retired ID가 활성 카탈로그에 없음
- 동일 출처와 동일 의미 흐름의 확실한 중복이 없음
- 활성 사례가 근거 필드와 공식 HTTPS URL을 가짐
- `official_warning`의 `victim_actions`가 원문 근거 없이 채워지지 않음
- `published_at: null`이면 유효한 `retrieved_at`이 존재함
- 격리 사례가 검색 로더에 포함되지 않음
- 추가된 8개 영역의 사례가 각각 독립된 공식 원문 근거를 가짐

기존 검색·질문·API 테스트 142개도 모두 통과해야 한다. 데이터 검증 테스트는 변경 전에 실패하는 것을 확인한 뒤 최소 변경으로 통과시킨다.

## Files and Boundaries

- `backend/data/cases/*.json`: 검증된 활성 사례
- `backend/data/case_quarantine/unverified_cases.json`: 검색에서 제외된 미확인 사례
- `backend/tests/fixtures/retired_case_ids.json`: 병합·퇴역 ID
- `backend/scripts/validate_case_catalog.py`: 근거 유형과 날짜 규칙 검증
- `backend/tests/test_case_catalog_validation.py`: 구조·근거·날짜·중복 회귀 테스트
- `backend/tests/test_retrieval.py`: 격리 제외 및 활성 사례 검색 회귀 테스트
- `docs/data/current-case-source-audit.md`: 사례별 최종 판정과 신규 수집 근거

현재 작업공간의 `frontend/next-env.d.ts`, 공모전 `.hwpx`, 기존 미추적 계획·출력 파일은 수정·스테이징·커밋하지 않는다.
