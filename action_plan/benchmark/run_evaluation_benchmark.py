from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence


BENCHMARK_ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = BENCHMARK_ROOT.parent
BACKEND_ROOT = PROJECT_ROOT / "backend"

for import_root in (PROJECT_ROOT, BACKEND_ROOT):
    import_path = str(import_root)
    if import_path not in sys.path:
        sys.path.insert(0, import_path)

from benchmark.benchmark import (  # noqa: E402
    DEFAULT_FIXTURE_PATH,
    METRIC_LABELS,
    BenchmarkValidationError,
    evaluate_benchmark,
    load_benchmark,
    write_reports,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="금융 SOS 통합 평가 벤치마크를 실행합니다."
    )
    parser.add_argument("--fixture", type=Path, default=DEFAULT_FIXTURE_PATH)
    parser.add_argument(
        "--json-out",
        type=Path,
        default=BENCHMARK_ROOT / "evaluation-benchmark-report.json",
    )
    parser.add_argument(
        "--markdown-out",
        type=Path,
        default=BENCHMARK_ROOT / "evaluation-benchmark-report.md",
    )
    return parser


def _display_metric(metric: dict) -> str:
    if "denominator" in metric:
        return (
            f"{metric['numerator']}/{metric['denominator']} "
            f"({metric['value']:.1%})"
        )
    return str(metric["value"])


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        document = load_benchmark(args.fixture)
        report = evaluate_benchmark(document)
        write_reports(report, args.json_out, args.markdown_out)
    except BenchmarkValidationError as exc:
        print(f"벤치마크 데이터 오류: {exc}", file=sys.stderr)
        return 2

    counts = report["counts"]
    print(
        f"시나리오 {counts['total']}개 "
        f"(사기 {counts['fraud']}개, 정상 {counts['normal']}개)"
    )
    for metric_name, metric in report["metrics"].items():
        print(f"- {METRIC_LABELS.get(metric_name, metric_name)}: {_display_metric(metric)}")
    print(f"전체 결과: {'통과' if report['passed'] else '실패'}")
    print(f"JSON 보고서: {args.json_out}")
    print(f"Markdown 보고서: {args.markdown_out}")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
