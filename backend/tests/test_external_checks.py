import httpx

from app.services.external_checks import ExternalCheckClient


def test_web_risk_marks_matching_url_as_dangerous() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "webrisk.googleapis.com"
        assert set(request.url.params.get_list("threatTypes")) == {
            "MALWARE",
            "SOCIAL_ENGINEERING",
            "UNWANTED_SOFTWARE",
        }
        return httpx.Response(200, json={"threat": {"threatTypes": ["SOCIAL_ENGINEERING"]}})

    client = ExternalCheckClient(
        web_risk_api_key="test-key",
        naver_client_id="test-id",
        naver_client_secret="test-secret",
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )

    result = client.check_url("https://phishing.example/login")

    assert result.status == "dangerous"
    assert result.target_label == "phishing.example"
    assert "안전" not in result.title


def test_web_risk_no_match_keeps_safety_caveat() -> None:
    client = ExternalCheckClient(
        web_risk_api_key="test-key",
        http_client=httpx.Client(
            transport=httpx.MockTransport(lambda _: httpx.Response(200, json={}))
        ),
    )

    result = client.check_url("https://example.com")

    assert result.status == "not_flagged"
    assert "안전 판정이 아닙니다" in result.description


def test_naver_phone_search_returns_titles_and_domains_without_claiming_verification() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "naverapihub.apigw.ntruss.com"
        assert request.headers["X-NCP-APIGW-API-KEY-ID"] == "test-id"
        return httpx.Response(
            200,
            json={
                "total": 2,
                "items": [
                    {
                        "title": "<b>기관 대표번호</b> 안내",
                        "link": "https://www.fsc.go.kr/contact",
                    }
                ],
            },
        )

    client = ExternalCheckClient(
        naver_client_id="test-id",
        naver_client_secret="test-secret",
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )

    result = client.check_phone_mentions("02-1234-5678")

    assert result.status == "mentions_found"
    assert result.target_label == "전화번호 끝 5678"
    assert result.references[0].title == "기관 대표번호 안내"
    assert result.references[0].domain == "www.fsc.go.kr"
    assert "공식번호 인증" in result.description


def test_naver_phone_search_marks_scam_context_as_an_advisory_signal() -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "total": 1,
                "items": [
                    {
                        "title": "보이스피싱 사칭 전화 신고",
                        "description": "안전계좌 송금을 요구한 피해 사례",
                        "link": "https://example.org/report",
                    }
                ],
            },
        )

    client = ExternalCheckClient(
        naver_client_id="test-id",
        naver_client_secret="test-secret",
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )

    result = client.check_phone_mentions("070-4499-2858", target_source="ocr")

    assert result.status == "suspicious_mentions"
    assert result.target_source == "ocr"
    assert {"보이스피싱", "사칭", "안전계좌"}.issubset(result.matched_keywords)
    assert "사기 확정" in result.description


def test_batch_lookup_combines_direct_and_ocr_targets_with_deduplication() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "webrisk.googleapis.com":
            return httpx.Response(200, json={})
        return httpx.Response(200, json={"total": 0, "items": []})

    client = ExternalCheckClient(
        web_risk_api_key="test-key",
        naver_client_id="test-id",
        naver_client_secret="test-secret",
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )

    results = client.check(
        {"url": "example.com/path", "phone": "02-1234-5678"},
        ocr_urls=["https://example.com/path", "www.second.example/login"],
        ocr_phones=["02 1234 5678", "070-4499-2858"],
    )

    assert [(result.kind, result.target_source) for result in results] == [
        ("url_reputation", "direct_input"),
        ("url_reputation", "ocr"),
        ("phone_mentions", "direct_input"),
        ("phone_mentions", "ocr"),
    ]


def test_external_lookup_failure_is_unavailable_not_safe() -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("timeout")

    client = ExternalCheckClient(
        web_risk_api_key="test-key",
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )

    result = client.check_url("https://example.com")

    assert result.status == "unavailable"
    assert "안전" in result.description
