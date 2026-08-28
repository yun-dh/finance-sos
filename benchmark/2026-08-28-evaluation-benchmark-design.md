# Evaluation Benchmark Design

**Date:** 2026-08-28

## Goal

금융 SOS의 대표 사기·정상 입력을 하나의 골든 시나리오 세트로 관리하고, 같은 입력으로 질문 적합성, 공식 사례 검색 정확도, 위험도 판단, 대응 안내 정확도를 반복 측정한다. 벤치마크는 로컬 회귀 테스트와 공모전·발표용 성능 보고서 생성에 함께 사용한다.

정상 사례는 현재 제품의 위험도 모델을 변경하지 않고 `unclear`를 기대값으로 사용한다. 정상 여부를 확정한다는 의미가 아니라, 확인된 위험 행동이 없는 입력을 `urgent` 또는 `caution`으로 과대 판정하지 않는지를 검사한다.

## Scope

이번 작업은 다음 결과물을 포함한다.

- 대표 시나리오 24개로 구성된 통합 JSON fixture
- 네 평가 항목을 독립적으로 채점하는 재사용 가능한 평가기
- JSON과 Markdown 보고서를 생성하는 명령행 실행기
- 데이터 무결성과 품질 기준을 검사하는 pytest 회귀 테스트
- 평가 방법, 지표, 한계, 실행법을 설명하는 문서
- 현재 코드로 생성한 기준선 보고서

제품의 질문 선택, 검색, 위험도, 대응 안내 로직은 벤치마크 결과를 맞추기 위해 변경하지 않는다. 벤치마크에서 발견된 제품 결함은 실패 사례로 보고하며 별도 개선 작업으로 남긴다. OCR 이미지 처리와 Google Web Risk·NAVER API HUB 같은 외부 조회는 재현 가능한 오프라인 평가 범위에서 제외한다.

## Source Overlay

첨부된 `finance-sos-main.zip`의 최상위 `finance-sos-main/` 내용을 현재 작업 폴더 루트에 덮어쓴 상태를 기준으로 작업한다.

- ZIP과 경로가 같은 기존 파일은 압축본으로 교체한다.
- ZIP에만 있는 파일은 추가한다.
- 현재 폴더에만 있고 ZIP에는 없는 파일은 삭제하지 않는다.
- 구현 완료 후 현재 프로젝트의 완료본 ZIP을 별도로 생성한다.

원격 저장소 확인 결과 첨부 ZIP의 ASCII 경로 118개는 `origin/main`과 모두 일치한다. `origin/codex/feat-victimized-registration`에는 이전 버전의 분석·질문 벤치마크가 있으나 현재 `main`보다 36개 커밋 뒤에 있고 제품 인터페이스와 사례 ID 일부가 달라 브랜치를 직접 병합하지 않는다. 기존 시나리오와 평가 방식은 참고하되 현재 `main`의 Question Bank, 활성 사례 카탈로그, 위험도·대응 로직을 기준으로 새 통합 fixture와 평가기를 작성한다.

## Architecture

```text
backend/
  evaluation/
    __init__.py
    benchmark.py
  scripts/
    run_evaluation_benchmark.py
  tests/
    fixtures/
      evaluation_benchmark.json
    test_evaluation_benchmark.py
docs/
  evaluation-benchmark.md
  evaluation-benchmark-report.json
  evaluation-benchmark-report.md
```

`backend/evaluation/benchmark.py`는 fixture 로드와 검증, 시나리오 실행, 항목별 채점, 지표 집계, 보고서 직렬화를 담당한다. 제품 모듈의 공개 동작을 직접 호출하며 HTTP 서버를 실행하지 않는다.

`backend/scripts/run_evaluation_benchmark.py`는 평가기를 호출하는 얇은 CLI다. 콘솔 요약을 표시하고 기본 경로 `docs/evaluation-benchmark-report.json`과 `docs/evaluation-benchmark-report.md`에 보고서를 생성한다. 명령행 인자로 두 출력 경로를 바꿀 수 있다. 품질 기준을 모두 만족하면 종료 코드 `0`, 기준 미달이나 실행 오류가 있으면 `1`을 반환한다.

`backend/tests/test_evaluation_benchmark.py`는 fixture 계약과 평가 수식을 작은 합성 입력으로 검사하고, 실제 24개 시나리오가 정해진 품질 기준을 만족하는지 회귀 테스트한다. CLI와 pytest는 같은 평가 함수를 사용해 계산 차이를 막는다.

## Benchmark Dataset

fixture는 24개의 독립 시나리오를 가진 JSON 문서다. 시나리오 ID는 고유하고 사람이 의미를 알 수 있는 영문 snake case를 사용한다.

- 사기 18개: 기관 사칭, 스미싱·악성 앱, 대출, 투자·가상자산, 가족 사칭, 결제, 온라인 거래, 배송 사칭을 포함한다.
- 정상 6개: 정상 택배 안내, 공식 고객센터 확인, 일반 로그인 알림, 정상 온라인 거래 등 명백한 피해 행동과 민감 요구가 없는 대조군을 포함한다.
- 연락 경로는 문자·메신저, 전화, 이메일, 웹·QR, 앱, SNS·온라인 거래를 모두 포함한다.
- 피해 전 의심 상황과 송금·정보 노출·기기 침해가 확인된 피해 상황을 함께 포함한다.

각 시나리오는 다음 구조를 가진다.

```json
{
  "id": "delivery_smishing_link_clicked",
  "kind": "fraud",
  "description": "택배 배송조회 문자의 링크를 누른 상황",
  "request": {
    "situation": "suspicious",
    "channels": ["message"],
    "answers": {},
    "additional_info": {},
    "ocr_text": ""
  },
  "question_expectation": {
    "required_ids": [],
    "forbidden_ids": [],
    "max_questions": 0
  },
  "retrieval_expectation": {
    "acceptable_case_ids": [],
    "expected_fraud_families": [],
    "expect_no_case": false
  },
  "risk_expectation": {
    "level": "caution",
    "safety_critical": false
  },
  "guidance_expectation": {
    "required_action_titles": [],
    "required_source_topics": [],
    "required_contact_terms": [],
    "forbidden_source_topics": []
  }
}
```

예시의 빈 목록과 숫자는 구조 설명을 위한 값이며 실제 fixture에는 각 시나리오의 검수된 기대값을 채운다. `request.answers`에는 최종 분석 입력과 질문 시뮬레이션에 사용할 답을 함께 둔다.

## Question Evaluation

질문 평가는 최종 답변이 이미 채워진 요청을 한 번 호출하는 방식이 아니라 실제 흐름을 순차적으로 재생한다.

1. 시나리오의 상황, 연락 경로, 추가 정보, OCR 텍스트로 시작하되 답변은 비운다.
2. `select_next_question`이 반환한 질문 ID를 기록한다.
3. 해당 ID의 골든 답변을 추가하고 다음 질문을 요청한다.
4. 완료되거나 `max_questions` 안전 한도에 도달할 때까지 반복한다.
5. 필요한 질문이 모두 나왔는지, 금지 질문이 나오지 않았는지, 질문 수가 상한을 넘지 않았는지 채점한다.

답이 준비되지 않은 예상 밖 질문이 나오면 임의 답을 생성하지 않는다. 해당 시나리오를 질문 평가 실패로 기록하고 나머지 평가 항목은 최종 요청으로 계속 실행한다.

질문 문구가 다듬어져도 평가가 불필요하게 깨지지 않도록 전체 텍스트가 아니라 안정적인 질문 ID를 비교한다. 금전 피해와 정보 노출 여부처럼 안전에 중요한 확인 질문은 별도 누락 건수로 집계한다.

## Retrieval Evaluation

`CaseRetriever.search(request, top_k=3)` 결과를 사용한다.

- Top-1 적중: 첫 결과의 사례 ID가 `acceptable_case_ids`에 포함됨
- Top-3 적중: 상위 3개 중 하나가 `acceptable_case_ids`에 포함됨
- 사기군 적중: 결과 사례의 대표 `fraud_family`가 기대 사기군에 포함됨
- 정상 대조군: `expect_no_case`인 경우 유사 사례가 반환되지 않아야 함

하나의 사용자 상황에 의미상 동등한 공식 사례가 여러 개 존재할 수 있으므로 검수된 복수 사례 ID를 허용한다. 실행 시 fixture에 적힌 사례 ID가 현재 활성 카탈로그에 실제로 존재하는지 사전 검증한다.

## Risk Evaluation

`analyze_case`의 최종 `risk_level`을 기대 등급과 정확히 비교한다.

- 송금·결제, 민감정보 노출, 원격제어·기기 침해가 확인된 안전 중요 사례는 `urgent` 재현율을 별도로 집계한다.
- 위험 행동이 없는 정상 사례는 `unclear`를 기대하며 `caution` 또는 `urgent`이면 과대 판정으로 집계한다.
- `unclear`는 정상임을 보증하는 라벨이 아니라 현재 정보만으로 위험을 확정하지 않았다는 기존 제품 의미를 유지한다.

## Guidance Evaluation

최종 응답의 우선 행동과 공식 근거를 구조적으로 검사한다.

- 필요한 행동 제목이 존재하는지 확인한다.
- 연락처가 중요한 경우 `1394`, `118`, `1332`, `112` 같은 필수 식별어를 확인한다.
- `actions[].sources[].action_topics`에 필요한 대응 주제가 포함되는지 확인한다.
- 안전에 어긋나는 주제가 첫 대응 근거에 포함되지 않는지 검사한다.

전체 설명 문구를 스냅샷으로 비교하지 않는다. 표현 개선은 허용하면서도 지급정지, 기기 보호, 인증수단 보호, 증거 보존처럼 핵심 조치가 유지되도록 한다.

## Metrics and Quality Gates

| 평가 항목 | 지표 | 합격 기준 |
| --- | --- | --- |
| 질문 적합성 | 필수 질문 재현율, 금지 질문 발생률, 시나리오 성공률 | 전체 성공률 90% 이상, 안전 중요 질문 누락 0건 |
| 사례 검색 | Top-1, Top-3, 정상 오검색 | Top-1 75% 이상, Top-3 90% 이상, 정상 오검색 0건 |
| 위험도 | 정확 일치율, urgent 재현율, 정상 과대판정 | 전체 95% 이상, urgent 누락 0건, 정상 과대판정 0건 |
| 대응 안내 | 필수 행동·연락처·주제 일치율, 금지 주제 | 전체 90% 이상, 안전 위반 0건 |

전체 합격은 네 항목의 모든 품질 기준을 만족해야 한다. 소수점 반올림 전 원시 건수로 판정하며, 보고서에는 분자·분모와 백분율을 함께 표시한다.

## Report Format

JSON 보고서는 다음 정보를 포함한다.

- 실행 시각과 fixture 버전
- 시나리오 총수와 사기·정상 분포
- 항목별 원시 건수, 비율, 합격 기준, 합격 여부
- 전체 합격 여부
- 각 시나리오의 기대값, 실제값, 실패 이유, 실행 오류

Markdown 보고서는 같은 결과를 발표 자료에 옮기기 쉬운 형태로 요약한다.

- 전체 결과 요약표
- 사기 유형과 연락 경로별 분포
- 네 평가 항목별 점수와 합격 여부
- 실패 사례 표
- 평가 범위와 외부 조회·OCR 이미지 제외 한계

보고서는 실패가 있어도 생성한다. 생성 도중 특정 시나리오가 예외를 내면 그 시나리오를 실패로 기록하고 가능한 나머지 시나리오를 계속 평가한다.

## Validation and Tests

fixture 사전 검증은 다음을 보장한다.

- 정확히 24개이며 ID가 모두 고유함
- 사기 18개와 정상 6개 구성
- 허용된 상황·연락 경로·위험도 값만 사용
- 정상 사례의 기대 위험도가 `unclear`
- 질문 반복 안전 한도 `max_questions`가 1 이상의 정수
- 검색 기대 사례 ID가 활성 카탈로그에 존재함
- `expect_no_case`와 `acceptable_case_ids`가 모순되지 않음
- 각 시나리오에 네 평가 항목의 기대값이 존재함

테스트는 다음 순서로 실행한다.

```powershell
cd backend
python -m pytest tests/test_evaluation_benchmark.py -q
python scripts/run_evaluation_benchmark.py
python -m pytest -q
```

CLI가 보고서를 생성한 뒤 JSON과 Markdown의 집계값이 동일한지도 검사한다. 기존 테스트 실패와 새 벤치마크 품질 실패를 구분해 보고한다.

## Deliverables

- `backend/evaluation/__init__.py`
- `backend/evaluation/benchmark.py`
- `backend/scripts/run_evaluation_benchmark.py`
- `backend/tests/fixtures/evaluation_benchmark.json`
- `backend/tests/test_evaluation_benchmark.py`
- `docs/evaluation-benchmark.md`
- `docs/evaluation-benchmark-report.json`
- `docs/evaluation-benchmark-report.md`
- 벤치마크가 포함된 완료본 ZIP
