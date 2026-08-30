# RAG 검색 벤치마크 기준선

내부 공식 사례 검색만 평가한다. 외부 LLM·웹 검색은 실행하지 않는다.

| 지표 | 결과 |
| --- | ---: |
| TOP1 | 43/80 (53.8%) |
| TOP3 | 46/80 (57.5%) |
| 정상·누락 입력 오검색 | 0 |
| 금지 사례 노출 | 1 |

## 그룹별 결과

| 그룹 | 통과 |
| --- | ---: |
| representative_fraud | 30/60 |
| hard_negative | 16/20 |
| normal_or_sparse | 15/15 |
| catalog_miss | 5/5 |

## 해석

- `representative_fraud`는 공식 사례 요약 기반의 카탈로그·점수 커버리지를 측정한다.
- `hard_negative`는 비슷한 단어가 있어도 다른 유형 사례를 피하는지 확인한다.
- `normal_or_sparse`와 `catalog_miss`는 내부 RAG가 근거 없이 사례를 만들어 내지 않는지 확인한다.
