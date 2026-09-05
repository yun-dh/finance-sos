from fastapi.testclient import TestClient
import httpx
import json

from app.main import app
from app.schemas import EcrmCrimeTypeRequest
from app.services.llm_ecrm_crime_type import LunaEcrmCrimeTypeClassifier, _context_for


OFFICIAL_CATALOG = [
    {
        "category": "사이버사기",
        "detail_type": "직거래사기",
        "description": "개인간 정상적인 직거래를 가장해 물품 또는 대금을 편취한 경우입니다.",
    },
    {
        "category": "사이버사기",
        "detail_type": "쇼핑몰사기",
        "description": "허위 쇼핑몰에서 물품 대금만 받고 물품을 보내지 않은 경우입니다.",
    },
]


def test_ecrm_context_preserves_confirmed_seller_identity_and_trade_facts() -> None:
    request = EcrmCrimeTypeRequest(
        situation="victimized",
        channels=["social_trade"],
        answers={
            "caller_claim": "trade_seller",
            "trade_status": ["payment_sent", "delivery_missing"],
            "exposed_info": "none",
            "requested_action": "unknown",
        },
        catalog=OFFICIAL_CATALOG,
    )

    context = _context_for(request)

    assert "중고거래·쇼핑몰 판매자" in context
    assert "거래 대금을 보냈다고 답했습니다." in context
    assert "거래한 상품을 받지 못했다고 답했습니다." in context
    assert "잘 모르겠어요" not in context


def test_ecrm_type_endpoint_leaves_recommendation_empty_when_luna_is_unavailable(monkeypatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    response = TestClient(app).post(
        "/api/ecrm-crime-type",
        json={
            "situation": "victimized",
            "channels": ["social_trade"],
            "answers": {"trade_status": ["payment_sent", "delivery_missing"]},
            "catalog": OFFICIAL_CATALOG,
        },
    )

    assert response.status_code == 200
    assert response.json() == {
        "status": "unavailable",
        "detail_type": None,
        "category": None,
        "reason": "현재는 유형 추천을 불러올 수 없어요. ECRM 공식 화면에서 직접 확인해주세요.",
        "evidence": [],
    }


def test_luna_ecrm_type_accepts_only_catalog_type_and_literal_evidence(monkeypatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")

    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        assert payload["store"] is False
        assert payload["text"]["format"]["type"] == "json_schema"
        assert payload["text"]["format"]["strict"] is True
        assert payload["text"]["format"]["schema"]["properties"]["detail_type"]["enum"] == [
            "직거래사기",
            "쇼핑몰사기",
            None,
        ]
        return httpx.Response(
            200,
            json={
                "output": [
                    {
                        "type": "message",
                        "content": [
                            {
                                "type": "output_text",
                                "text": '{"detail_type":"직거래사기","evidence":["거래 대금을 보냈다고 답했습니다.","거래한 상품을 받지 못했다고 답했습니다."]}',
                            }
                        ],
                    }
                ]
            },
        )

    request = EcrmCrimeTypeRequest(
        situation="victimized",
        channels=["social_trade"],
        answers={"trade_status": ["payment_sent", "delivery_missing"]},
        catalog=OFFICIAL_CATALOG,
    )
    service = LunaEcrmCrimeTypeClassifier(client=httpx.Client(transport=httpx.MockTransport(handler)))

    result = service.classify(request)

    assert result.status == "ai"
    assert result.detail_type == "직거래사기"
    assert result.reason == "입력한 내용에서 확인된 사실을 ECRM 공식 유형 정의와 비교해 가장 가까운 유형으로 추천했어요."
    assert result.evidence == ["거래 대금을 보냈다고 답했습니다.", "거래한 상품을 받지 못했다고 답했습니다."]


def test_luna_ecrm_type_keeps_null_as_no_recommendation(monkeypatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "output": [
                    {
                        "type": "message",
                        "content": [{"type": "output_text", "text": '{"detail_type":null,"evidence":[]}'}],
                    }
                ]
            },
        )

    request = EcrmCrimeTypeRequest(
        situation="suspicious",
        channels=["phone"],
        additional_info={"description": "전화가 한 번 왔어요."},
        catalog=OFFICIAL_CATALOG,
    )
    service = LunaEcrmCrimeTypeClassifier(client=httpx.Client(transport=httpx.MockTransport(handler)))

    result = service.classify(request)

    assert result.status == "no_match"
    assert result.detail_type is None
