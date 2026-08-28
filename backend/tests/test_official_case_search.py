from app.services.case_profile import CaseProfile
from app.services.official_case_search import (
    OfficialCaseSearch,
    build_official_case_query,
    validate_external_cases,
)


def test_query_is_generated_from_profile_without_personal_values() -> None:
    profile = CaseProfile(
        fraud_family=("online_trade_fraud",),
        impersonated_entity=("seller",),
        requested_actions=("off_platform_payment",),
    )

    query = build_official_case_query(profile)

    assert "온라인 거래 사기" in query
    assert "판매자" in query
    assert "공식 사례" in query
    assert "010" not in query


def test_external_results_require_verified_allowed_https_sources() -> None:
    profile = CaseProfile(fraud_family=("online_trade_fraud",))
    results = validate_external_cases(
        {
            "cases": [
                {
                    "title": "온라인 거래 사기 사례",
                    "description": "판매자와 플랫폼 밖 계좌이체를 유도한 공식 안내입니다.",
                    "source_url": "https://ecrm.police.go.kr/minwon/crs/quick/cyber1",
                    "institution": "경찰청 사이버범죄 신고시스템",
                    "published_at": "",
                    "similar_reasons": ["온라인 거래 사기"],
                },
                {
                    "title": "비공식 결과",
                    "description": "온라인 거래 사기입니다.",
                    "source_url": "https://example.com/post",
                    "institution": "블로그",
                    "published_at": "",
                    "similar_reasons": ["온라인 거래 사기"],
                },
            ]
        },
        source_urls={"https://ecrm.police.go.kr/minwon/crs/quick/cyber1"},
        profile=profile,
    )

    assert len(results) == 1
    assert results[0].institution == "경찰청 사이버범죄 신고시스템"
    assert results[0].origin == "external_official_search"


def test_external_search_skips_network_without_api_key(monkeypatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    assert OfficialCaseSearch().search(CaseProfile(fraud_family=("loan_fraud",))) == []
