from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_health_endpoint_returns_ok() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_analyze_returns_structured_guidance_for_transfer() -> None:
    response = client.post(
        "/api/analyze",
        json={
            "situation": "victimized",
            "answers": {
                "transfer": "네, 보냈어요",
                "personal_info": "네, 입력했어요",
            },
            "has_attachment": True,
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["risk_level"] == "urgent"
    assert body["summary"]
    assert body["signals"]
    assert body["similar_cases"]
    assert body["actions"]
    assert body["disclaimer"]


def test_analyze_rejects_unknown_situation() -> None:
    response = client.post(
        "/api/analyze",
        json={"situation": "unknown", "answers": {}},
    )

    assert response.status_code == 422
