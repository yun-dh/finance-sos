# 유사 사례 RAG 평가셋

`backend/tests/fixtures/retrieval_benchmark_100.json`은 내부 공식 사례 검색만 평가하는 100개 입력 세트다. 기존 24개 통합 벤치마크와 달리 Question Bank, 위험도, 대응 안내, 외부 검색 API를 측정하지 않는다.

| 그룹 | 수 | 목적 |
| --- | ---: | --- |
| `representative_fraud` | 60 | 공식 사례 카탈로그와 프로필·텍스트 점수의 유형별 커버리지 확인 |
| `hard_negative` | 20 | 비슷한 키워드의 다른 사기 유형을 잘못 노출하지 않는지 확인 |
| `normal_or_sparse` | 15 | 근거 없는 사기 사례를 억지로 표시하지 않는지 확인 |
| `catalog_miss` | 5 | 내부 사례가 부족한 신종·희소 입력에서 빈 결과와 외부 검색 후보 전환을 확인 |

60개 커버리지 입력은 새 사기 사실을 만든 데이터가 아니다. 현재 공식 사례의 `case_summary`와 `source_case_id`를 사용해, 사례 카탈로그·프로필·점수 계산의 누락을 찾는다. 실제 사용자 문장 일반화 성능은 기존 24개 검수 시나리오와 하드 네거티브 그룹을 함께 봐야 한다.

실행:

```bash
cd backend
python scripts/run_retrieval_benchmark.py
```

Luna 보완 프로필을 포함한 실제 운영 흐름 평가는 API 키를 환경 변수로 설정한 뒤 실행한다. 이 실행은 100회 모델 호출을 하므로, 단위 테스트나 기본 CI에서는 사용하지 않는다.

```bash
cd backend
set -a && source .env && set +a
python scripts/run_retrieval_benchmark.py --online \
  --json-out ../benchmark/retrieval-benchmark-luna-report.json \
  --markdown-out ../benchmark/retrieval-benchmark-luna-report.md
```

출력은 `benchmark/retrieval-benchmark-report.json`과 `benchmark/retrieval-benchmark-report.md`에 생성된다.
