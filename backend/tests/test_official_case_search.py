from app.services.case_profile import CaseProfile
from app.services.official_case_search import (
    WEB_SEARCH_TIMEOUT_SECONDS,
    OfficialCaseSearch,
    build_official_case_query,
    response_output_text,
    validate_external_cases,
)
import httpx
import json


def test_query_is_generated_from_profile_without_personal_values() -> None:
    profile = CaseProfile(
        fraud_family=("online_trade_fraud",),
        impersonated_entity=("seller",),
        requested_actions=("off_platform_payment",),
    )

    query = build_official_case_query(profile)

    assert "온라인 거래 사기" in query
    assert "판매자" in query
    assert "중고거래" in query
    assert "공식 사례" in query
    assert "010" not in query


def test_external_results_require_two_specific_signals_when_profile_has_multiple() -> None:
    profile = CaseProfile(
        fraud_family=("online_trade_fraud",),
        impersonated_entity=("seller",),
        requested_actions=("off_platform_payment",),
    )
    results = validate_external_cases(
        {
            "cases": [
                {
                    "title": "가짜 환전 사이트 주의",
                    "description": "온라인 거래를 가장한 환전 사이트 사기입니다.",
                    "source_url": "https://kisa.or.kr/402/form?postSeq=1",
                    "institution": "한국인터넷진흥원",
                    "published_at": "",
                    "similar_reasons": [],
                },
                {
                    "title": "중고거래 판매자 계좌이체 사기",
                    "description": "중고거래 판매자가 플랫폼 밖 계좌이체를 요구한 뒤 연락을 끊은 사례입니다.",
                    "source_url": "https://ecrm.police.go.kr/minwon/crs/quick/cyber1",
                    "institution": "경찰청 사이버범죄 신고시스템",
                    "published_at": "",
                    "similar_reasons": [],
                },
            ]
        },
        source_urls={
            "https://kisa.or.kr/402/form?postSeq=1",
            "https://ecrm.police.go.kr/minwon/crs/quick/cyber1",
        },
        profile=profile,
    )

    assert [result.title for result in results] == ["중고거래 판매자 계좌이체 사기"]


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


def test_web_search_request_does_not_use_json_mode() -> None:
    captured: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured.update(json.loads(request.content))
        return httpx.Response(200, json={"output_text": '{"cases": []}'})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    service = OfficialCaseSearch(client=client)
    service._post("test-key", "온라인 거래 사기 공식 사례")

    assert "text" not in captured
    assert captured["tools"][0]["type"] == "web_search"


def test_web_search_has_a_timeout_suitable_for_remote_retrieval() -> None:
    assert WEB_SEARCH_TIMEOUT_SECONDS >= 45


def test_response_output_text_reads_rest_api_message_content() -> None:
    payload = {
        "output": [
            {"type": "web_search_call"},
            {"type": "message", "content": [{"type": "output_text", "text": '{"cases": []}'}]},
        ]
    }

    assert response_output_text(payload) == '{"cases": []}'
