"""Run the offline 100-scenario internal-case retrieval benchmark."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from evaluation.retrieval_benchmark import evaluate_retrieval_benchmark, load_retrieval_benchmark
from app.services.llm_case_profile import LunaProfileEnricher


ROOT = Path(__file__).resolve().parents[2]


def markdown(report: dict) -> str:
    metrics = report["metrics"]
    mode = "Luna 보완 프로필 포함" if report["profile_mode"] == "luna_enriched" else "규칙 기반 프로필만 사용"
    lines = ["# RAG 검색 벤치마크 기준선", "", f"평가 모드: {mode}. 외부 웹 검색은 실행하지 않는다.", "", "| 지표 | 결과 |", "| --- | ---: |"]
    for name in ("top1", "top3"):
        item = metrics[name]
        lines.append(f"| {name.upper()} | {item['numerator']}/{item['denominator']} ({item['numerator'] / item['denominator'] * 100:.1f}%) |")
    lines.extend([f"| 정상·누락 입력 오검색 | {metrics['false_matches']} |", f"| 금지 사례 노출 | {metrics['forbidden_matches']} |", "", "## 그룹별 결과", "", "| 그룹 | 통과 |", "| --- | ---: |"])
    for group, item in metrics["groups"].items():
        lines.append(f"| {group} | {item['passed']}/{item['total']} |")
    lines.extend(["", "## 해석", "", "- `representative_fraud`는 공식 사례 요약 기반의 카탈로그·점수 커버리지를 측정한다.", "- `hard_negative`는 비슷한 단어가 있어도 다른 유형 사례를 피하는지 확인한다.", "- `normal_or_sparse`와 `catalog_miss`는 내부 RAG가 근거 없이 사례를 만들어 내지 않는지 확인한다."])
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json-out", type=Path, default=ROOT / "benchmark" / "retrieval-benchmark-report.json")
    parser.add_argument("--markdown-out", type=Path, default=ROOT / "benchmark" / "retrieval-benchmark-report.md")
    parser.add_argument("--online", action="store_true", help="Luna API로 입력별 프로필을 보완한 뒤 평가합니다.")
    args = parser.parse_args()
    if args.online and not os.getenv("OPENAI_API_KEY", "").strip():
        parser.error("--online requires OPENAI_API_KEY in the process environment")
    report = evaluate_retrieval_benchmark(
        load_retrieval_benchmark(),
        profile_enricher=LunaProfileEnricher() if args.online else None,
    )
    args.json_out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    args.markdown_out.write_text(markdown(report), encoding="utf-8")
    print(markdown(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
