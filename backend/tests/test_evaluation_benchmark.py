def test_existing_integration_fixture_is_loadable() -> None:
    from evaluation.benchmark import load_benchmark

    document = load_benchmark()

    assert len(document["scenarios"]) == 24
