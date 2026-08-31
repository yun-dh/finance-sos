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


def test_retrieval_evaluation_merges_luna_profile_before_search() -> None:
    from app.services.case_profile import CaseProfile
    from evaluation.retrieval_benchmark import evaluate_retrieval_scenario

    class FakeEnricher:
        def enrich(self, request):
            return CaseProfile(
                fraud_family=("crypto_asset_fraud",),
                impersonated_entity=("crypto_exchange",),
                lure=("identity_verification",),
                contact_channels=("email",),
                requested_actions=("click_link", "credentials", "verification_code"),
                attack_techniques=("impersonation", "phishing_link", "fake_website"),
                target_assets=("crypto_asset", "credentials"),
                payment_methods=("crypto",),
                urgency_tactics=("threat", "time_pressure"),
            )

    scenario = {
        "id": "luna_profile_merge",
        "group": "representative_fraud",
        "description": "Luna 보완 프로필을 검색에 병합한다",
        "request": {
            "situation": "suspicious",
            "channels": ["email"],
            "answers": {"financial_loss": "none", "exposed_info": ["none"]},
            "additional_info": {},
            "ocr_text": "새 기기 로그인 안내 메일을 받았어요.",
        },
        "retrieval_expectation": {
            "acceptable_case_ids": ["kisa_crypto_exchange_new_device_email_001"],
            "forbidden_case_ids": [],
            "expect_no_case": False,
        },
    }

    result = evaluate_retrieval_scenario(scenario, profile_enricher=FakeEnricher())

    assert result["profile_mode"] == "luna_enriched"
    assert result["actual_case_ids"]
