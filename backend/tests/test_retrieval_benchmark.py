import pytest
from collections import Counter


def test_retrieval_benchmark_rejects_an_empty_scenario_list() -> None:
    from evaluation.retrieval_benchmark import RetrievalBenchmarkValidationError, validate_retrieval_benchmark

    with pytest.raises(RetrievalBenchmarkValidationError, match="exactly 100"):
        validate_retrieval_benchmark({"version": "1.0", "scenarios": []})


def test_retrieval_fixture_has_reviewed_group_distribution() -> None:
    from evaluation.retrieval_benchmark import load_retrieval_benchmark

    document = load_retrieval_benchmark()

    assert Counter(item["group"] for item in document["scenarios"]) == {
        "representative_fraud": 60,
        "hard_negative": 20,
        "normal_or_sparse": 15,
        "catalog_miss": 5,
    }
