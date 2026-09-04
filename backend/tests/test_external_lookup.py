from app.schemas import AnalyzeRequest, ExternalLookup, ExternalPhoneResult, ExternalURLResult
from app.services import external_lookup
from app.services.external_lookup import (
    extract_lookup_targets,
    lookup_institution_contact,
    lookup_external_targets,
    mask_phone_for_display,
    mask_url_for_display,
    verify_business_name_with_naver,
)


class FakeResponse:
    def __init__(self, status_code: int, payload: dict) -> None:
        self.status_code = status_code
        self._payload = payload

    def json(self) -> dict:
        return self._payload


class FakeClient:
    def __init__(self, responses: list[FakeResponse]) -> None:
        self.responses = iter(responses)
        self.calls: list[tuple[str, dict]] = []

    def get(self, url: str, **kwargs: object) -> FakeResponse:
        self.calls.append((url, kwargs))
        return next(self.responses)


def test_naver_business_verification_confirms_only_known_official_domain(monkeypatch) -> None:
    monkeypatch.setenv("NAVER_API_HUB_CLIENT_ID", "naver-id")
    monkeypatch.setenv("NAVER_API_HUB_CLIENT_SECRET", "naver-secret")
    client = FakeClient([
        FakeResponse(200, {
            "items": [{"title": "스타벅스 공식", "link": "https://www.starbucks.co.kr/index.do"}],
        }),
    ])

    result = verify_business_name_with_naver("스타벅스", client=client)

    assert result.status == "confirmed_official"
    assert client.calls[0][1]["params"]["query"] == '"스타벅스" 공식 홈페이지'


def test_institution_contact_prefers_reviewed_official_bank_registry() -> None:
    result = lookup_institution_contact("농협")

    assert result.status == "official_registry"
    assert result.organization == "NH농협은행"
    assert {item.number for item in result.phone_numbers} == {"16613000", "15223000"}
    assert result.phone_numbers[0].href.startswith("tel:")


def test_institution_contact_uses_naver_as_an_explicitly_labelled_fallback(monkeypatch) -> None:
    monkeypatch.setenv("NAVER_API_HUB_CLIENT_ID", "naver-id")
    monkeypatch.setenv("NAVER_API_HUB_CLIENT_SECRET", "naver-secret")
    monkeypatch.setattr(external_lookup, "_load_official_customer_service_numbers", lambda: {})
    client = FakeClient([
        FakeResponse(200, {
            "items": [{
                "title": "새 금융은행 고객센터 1577-1234",
                "link": "https://bank.example.kr/customer",
                "description": "사고신고 대표번호 1577-1234",
            }],
        }),
    ])

    result = lookup_institution_contact("새 금융은행", client=client)

    assert result.status == "naver_api"
    assert result.phone_numbers[0].number == "15771234"
    assert result.provider == "NAVER API HUB"
    assert "공개 검색" in result.notice


def test_naver_business_verification_keeps_ambiguous_results_reviewable(monkeypatch) -> None:
    monkeypatch.setenv("NAVER_API_HUB_CLIENT_ID", "naver-id")
    monkeypatch.setenv("NAVER_API_HUB_CLIENT_SECRET", "naver-secret")
    client = FakeClient([
        FakeResponse(200, {
            "items": [{"title": "새봄상회 후기", "link": "https://blog.example/review"}],
        }),
    ])

    result = verify_business_name_with_naver("주식회사 새봄상회", client=client)

    assert result.status == "unverified"


def test_naver_business_verification_does_not_confirm_brand_impersonation(monkeypatch) -> None:
    monkeypatch.setenv("NAVER_API_HUB_CLIENT_ID", "naver-id")
    monkeypatch.setenv("NAVER_API_HUB_CLIENT_SECRET", "naver-secret")
    client = FakeClient([
        FakeResponse(200, {
            "items": [{"title": "스타벅스 공식", "link": "https://www.starbucks.co.kr/index.do"}],
        }),
    ])

    result = verify_business_name_with_naver("스타벅스 고객센터 김철수", client=client)

    assert result.status == "unverified"


def test_naver_business_verification_is_unavailable_without_server_credentials(monkeypatch) -> None:
    monkeypatch.delenv("NAVER_API_HUB_CLIENT_ID", raising=False)
    monkeypatch.delenv("NAVER_API_HUB_CLIENT_SECRET", raising=False)

    assert verify_business_name_with_naver("스타벅스").status == "unavailable"


def test_extract_lookup_targets_normalizes_and_deduplicates_manual_and_ocr_values() -> None:
    targets = extract_lookup_targets(
        {
            "url": "https://evil.example/login?token=secret",
            "phone": "010-1234-5678",
            "description": "다른 주소 https://evil.example/login?token=other, 070 7739 1535",
        },
        "문자에 https://evil.example/login?token=ocr 와 01012345678 이 있어요.",
    )

    assert targets.urls == (
        "https://evil.example/login?token=secret",
        "https://evil.example/login?token=other",
        "https://evil.example/login?token=ocr",
    )
    assert targets.phones == ("01012345678", "07077391535")


def test_extract_lookup_targets_keeps_customer_service_phone_numbers() -> None:
    targets = extract_lookup_targets({"phone": "1588-1689"})

    assert targets.phones == ("15881689",)


def test_external_lookup_searches_customer_service_numbers_in_standard_format(monkeypatch) -> None:
    monkeypatch.setenv("NAVER_API_HUB_CLIENT_ID", "naver-id")
    monkeypatch.setenv("NAVER_API_HUB_CLIENT_SECRET", "naver-secret")
    client = FakeClient(
        [
            FakeResponse(200, {"total": 0, "items": []}),
            FakeResponse(200, {"total": 0, "items": []}),
        ]
    )

    result = lookup_external_targets(
        AnalyzeRequest(
            situation="suspicious",
            additional_info={"phone": "15881689"},
            external_lookup_consent=True,
        ),
        client=client,
    )

    assert result.phones[0].status == "no_public_mentions"
    assert client.calls[0][1]["params"]["query"] == '"1588-1689"'
    assert client.calls[1][1]["params"]["query"] == '"1588-1689" 사기 스팸 보이스피싱'


def test_official_customer_service_number_is_verified_from_a_trusted_search_domain(monkeypatch) -> None:
    monkeypatch.setenv("NAVER_API_HUB_CLIENT_ID", "naver-id")
    monkeypatch.setenv("NAVER_API_HUB_CLIENT_SECRET", "naver-secret")
    monkeypatch.setattr(external_lookup, "_trusted_organization_for_phone", lambda phone: None)
    client = FakeClient(
        [
            FakeResponse(
                200,
                {
                    "total": 1,
                    "items": [
                        {
                            "title": "KB국민카드 고객센터 1588-1688",
                            "link": "https://m.kbcard.com/customer-center",
                            "description": "KB국민카드 고객센터 전화번호는 1588-1688입니다.",
                        }
                    ],
                },
            ),
            FakeResponse(200, {"total": 0, "items": []}),
        ]
    )

    result = lookup_external_targets(
        AnalyzeRequest(
            situation="suspicious",
            additional_info={"phone": "1588-1688"},
            external_lookup_consent=True,
        ),
        client=client,
    )

    assert result.phones[0].status == "official_match"
    assert result.phones[0].organization == "㈜케이비국민카드"
    assert result.phones[0].verification_url == "https://m.kbcard.com/customer-center"
    assert client.calls[0][1]["params"]["query"] == '"1588-1688"'


def test_external_lookup_matches_a_fine_registered_phone_before_naver_search(monkeypatch) -> None:
    monkeypatch.setenv("NAVER_API_HUB_CLIENT_ID", "naver-id")
    monkeypatch.setenv("NAVER_API_HUB_CLIENT_SECRET", "naver-secret")
    client = FakeClient([])

    result = lookup_external_targets(
        AnalyzeRequest(
            situation="suspicious",
            additional_info={"phone": "1599-8000"},
            external_lookup_consent=True,
        ),
        client=client,
    )

    assert result.phones[0].status == "official_match"
    assert result.phones[0].organization == "신한은행"
    assert client.calls == []


def test_shared_fine_domain_preserves_each_organization_and_phone(monkeypatch, tmp_path) -> None:
    registry_path = tmp_path / "trusted_financial_domains.json"
    registry_path.write_text(
        "["
        '{"domain":"shared.example.kr","organization":"첫 번째 기관",'
        '"phone_numbers":["0211111111"]},'
        '{"domain":"shared.example.kr","organization":"두 번째 기관",'
        '"phone_numbers":["0222222222"]},'
        '{"domain":"20170228","organization":"잘못 읽힌 값",'
        '"phone_numbers":["0233333333"]}'
        "]",
        encoding="utf-8",
    )
    monkeypatch.setattr(external_lookup, "TRUSTED_FINANCIAL_DOMAINS_PATH", registry_path)
    external_lookup._load_trusted_financial_domains.cache_clear()
    external_lookup._trusted_organization_for_phone.cache_clear()

    assert external_lookup._trusted_organization_for_phone("0211111111").organization == "첫 번째 기관"
    assert external_lookup._trusted_organization_for_phone("0222222222").organization == "두 번째 기관"
    assert external_lookup._trusted_organization_for_phone("0233333333") is None
    assert external_lookup._trusted_organization_for_url("https://shared.example.kr") == "공식 금융기관 도메인"


def test_external_lookup_discards_public_search_results_without_the_phone_number(monkeypatch) -> None:
    monkeypatch.setenv("NAVER_API_HUB_CLIENT_ID", "naver-id")
    monkeypatch.setenv("NAVER_API_HUB_CLIENT_SECRET", "naver-secret")
    client = FakeClient(
        [
            FakeResponse(
                200,
                {
                    "total": 474061,
                    "items": [
                        {
                            "title": "보이스피싱 피해 시 대처방법",
                            "link": "https://example.com/guide",
                            "description": "보이스피싱 피해를 예방하는 일반 안내입니다.",
                        }
                    ],
                },
            ),
            FakeResponse(200, {"total": 0, "items": []}),
        ]
    )

    result = lookup_external_targets(
        AnalyzeRequest(
            situation="suspicious",
            additional_info={"phone": "070-7739-1535"},
            external_lookup_consent=True,
        ),
        client=client,
    )

    assert result.phones[0].status == "no_public_mentions"
    assert result.phones[0].total == 0
    assert result.phones[0].items == []


def test_external_lookup_checks_an_exact_number_before_searching_for_risk_mentions(monkeypatch) -> None:
    monkeypatch.setenv("NAVER_API_HUB_CLIENT_ID", "naver-id")
    monkeypatch.setenv("NAVER_API_HUB_CLIENT_SECRET", "naver-secret")
    client = FakeClient(
        [
            FakeResponse(
                200,
                {
                    "total": 1,
                    "items": [
                        {
                            "title": "070-7739-1535 번호 정보",
                            "link": "https://example.com/number-info",
                            "description": "070-7739-1535에 대한 공개 정보입니다.",
                        }
                    ],
                },
            ),
            FakeResponse(200, {"total": 0, "items": []}),
        ]
    )

    lookup_external_targets(
        AnalyzeRequest(
            situation="suspicious",
            additional_info={"phone": "070-7739-1535"},
            external_lookup_consent=True,
        ),
        client=client,
    )

    assert client.calls[0][1]["params"]["query"] == '"070-7739-1535"'
    assert client.calls[1][1]["params"]["query"] == '"070-7739-1535" 사기 스팸 보이스피싱'


def test_display_values_hide_phone_middle_digits_and_url_path() -> None:
    assert mask_phone_for_display("07077391535") == "070-****-1535"
    assert mask_phone_for_display("0212345678") == "02-****-5678"
    assert mask_phone_for_display("15881689") == "1588-****"
    assert mask_url_for_display("https://evil.example/login?token=secret") == "https://evil.example/…"


def test_external_lookup_models_keep_provider_specific_statuses() -> None:
    result = ExternalLookup(
        consented=True,
        urls=[
            ExternalURLResult(
                display_value="https://evil.example/…",
                status="detected",
                threat_types=["SOCIAL_ENGINEERING"],
                provider="Google Web Risk",
            )
        ],
        phones=[
            ExternalPhoneResult(
                display_value="010-****-5678",
                status="mentions_found",
                total=1,
                items=[],
                provider="NAVER API HUB",
            )
        ],
    )

    assert result.consented is True
    assert result.urls[0].status == "detected"
    assert result.phones[0].status == "mentions_found"


def test_external_lookup_does_not_call_providers_without_consent(monkeypatch) -> None:
    monkeypatch.setenv("WEB_RISK_API_KEY", "web-risk-test-key")
    monkeypatch.setenv("NAVER_API_HUB_CLIENT_ID", "naver-id")
    monkeypatch.setenv("NAVER_API_HUB_CLIENT_SECRET", "naver-secret")
    client = FakeClient([])

    result = lookup_external_targets(
        AnalyzeRequest(
            situation="suspicious",
            additional_info={
                "url": "https://example.com",
                "phone": "010-1234-5678",
            },
            external_lookup_consent=False,
        ),
        client=client,
    )

    assert result.consented is False
    assert result.urls == []
    assert result.phones == []
    assert client.calls == []


def test_external_lookup_parses_web_risk_detection_and_naver_mentions(monkeypatch) -> None:
    monkeypatch.setenv("WEB_RISK_API_KEY", "web-risk-test-key")
    monkeypatch.setenv("NAVER_API_HUB_CLIENT_ID", "naver-id")
    monkeypatch.setenv("NAVER_API_HUB_CLIENT_SECRET", "naver-secret")
    client = FakeClient(
        [
            FakeResponse(
                200,
                {"threat": {"threatTypes": ["SOCIAL_ENGINEERING"]}},
            ),
            FakeResponse(
                200,
                {
                    "total": 1,
                    "items": [
                        {
                            "title": "<b>01012345678</b> 스팸 신고",
                            "link": "https://example.com/report",
                            "description": "공개 신고 내용입니다.",
                        }
                    ],
                },
            ),
            FakeResponse(
                200,
                {
                    "total": 1,
                    "items": [
                        {
                            "title": "<b>01012345678</b> 스팸 신고",
                            "link": "https://example.com/report",
                            "description": "공개 신고 내용입니다.",
                        }
                    ],
                },
            ),
        ]
    )

    result = lookup_external_targets(
        AnalyzeRequest(
            situation="suspicious",
            additional_info={
                "url": "https://evil.example/login",
                "phone": "010-1234-5678",
            },
            external_lookup_consent=True,
        ),
        client=client,
    )

    assert result.consented is True
    assert result.urls[0].status == "detected"
    assert result.urls[0].threat_types == ["SOCIAL_ENGINEERING"]
    assert result.phones[0].status == "mentions_found"
    assert result.phones[0].total == 1
    assert result.phones[0].items[0].title == "스팸 신고"
    assert result.phones[0].items[0].source_domain == "example.com"
    assert "01012345678" not in result.model_dump_json()
    assert len(client.calls) == 3
    assert client.calls[0][0].startswith("https://webrisk.googleapis.com/")
    assert client.calls[1][0].startswith("https://naverapihub.apigw.ntruss.com/")
    assert client.calls[2][1]["headers"]["X-NCP-APIGW-API-KEY"] == "naver-secret"


def test_external_lookup_distinguishes_no_match_and_unavailable(monkeypatch) -> None:
    monkeypatch.delenv("WEB_RISK_API_KEY", raising=False)
    monkeypatch.delenv("NAVER_API_HUB_CLIENT_ID", raising=False)
    monkeypatch.delenv("NAVER_API_HUB_CLIENT_SECRET", raising=False)

    result = lookup_external_targets(
        AnalyzeRequest(
            situation="suspicious",
            additional_info={
                "url": "https://example.com",
                "phone": "010-1234-5678",
            },
            external_lookup_consent=True,
        ),
        client=FakeClient([]),
    )

    assert result.urls[0].status == "unavailable"
    assert result.phones[0].status == "unavailable"


def test_external_lookup_returns_unavailable_when_provider_fails(monkeypatch) -> None:
    monkeypatch.setenv("WEB_RISK_API_KEY", "web-risk-test-key")
    monkeypatch.setenv("NAVER_API_HUB_CLIENT_ID", "naver-id")
    monkeypatch.setenv("NAVER_API_HUB_CLIENT_SECRET", "naver-secret")
    client = FakeClient([FakeResponse(500, {"error": "secret provider detail"})])

    result = lookup_external_targets(
        AnalyzeRequest(
            situation="suspicious",
            additional_info={"url": "https://evil.example/login"},
            external_lookup_consent=True,
        ),
        client=client,
    )

    assert result.urls[0].status == "unavailable"
    assert "secret provider detail" not in result.model_dump_json()


def test_phone_search_keeps_one_result_per_canonical_source_domain(monkeypatch) -> None:
    monkeypatch.setenv("NAVER_API_HUB_CLIENT_ID", "naver-id")
    monkeypatch.setenv("NAVER_API_HUB_CLIENT_SECRET", "naver-secret")
    client = FakeClient(
        [
            FakeResponse(200, {"total": 0, "items": []}),
            FakeResponse(
                200,
                {
                    "total": 3,
                    "items": [
                        {
                            "title": "07077391535 스팸 신고",
                            "link": "https://www.thecall.co.kr/number/07077391535",
                            "description": "스팸 의심 전화번호 정보",
                        },
                        {
                            "title": "07077391535 번호 정보",
                            "link": "https://thecall.co.kr/bbs/board.php?bo_table=phone",
                            "description": "같은 출처의 다른 게시물",
                        },
                        {
                            "title": "07077391535 번호 조회",
                            "link": "https://junkcall.org/kr/?q=07077391535",
                            "description": "다른 공개 번호 정보",
                        },
                    ],
                },
            ),
        ]
    )

    result = lookup_external_targets(
        AnalyzeRequest(
            situation="suspicious",
            additional_info={"phone": "070-7739-1535"},
            external_lookup_consent=True,
        ),
        client=client,
    )

    assert result.phones[0].status == "mentions_found"
    assert [item.source_domain for item in result.phones[0].items] == [
        "thecall.co.kr",
        "junkcall.org",
    ]
    assert [item.link for item in result.phones[0].items] == [
        "https://www.thecall.co.kr/number/07077391535",
        "https://junkcall.org/kr/?q=07077391535",
    ]


def test_phone_search_summarizes_thecall_signal_without_boilerplate(monkeypatch) -> None:
    monkeypatch.setenv("NAVER_API_HUB_CLIENT_ID", "naver-id")
    monkeypatch.setenv("NAVER_API_HUB_CLIENT_SECRET", "naver-secret")
    client = FakeClient(
        [
            FakeResponse(200, {"total": 0, "items": []}),
            FakeResponse(
                200,
                {
                    "total": 1,
                    "items": [
                        {
                            "title": "07077391535 / 07077391535 번호 정보 인터넷전화 조회 3,505",
                            "link": "https://www.thecall.co.kr/number/07077391535",
                            "description": (
                                "2019.09.24 13:30 한눈보기 삭제요청 "
                                "수신할 필요 없는 스팸 의심 전화번호라면, 댓글과 투표로 정보를 남겨주세요. "
                                "마케팅 스팸문자 발송"
                            ),
                        }
                    ],
                },
            ),
        ]
    )

    result = lookup_external_targets(
        AnalyzeRequest(
            situation="suspicious",
            additional_info={"phone": "070-7739-1535"},
            external_lookup_consent=True,
        ),
        client=client,
    )

    item = result.phones[0].items[0]
    assert item.title == "스팸 의심 번호"
    assert item.description == "마케팅 스팸문자 발송"
    assert "조회" not in item.description
    assert "댓글과 투표" not in item.description
