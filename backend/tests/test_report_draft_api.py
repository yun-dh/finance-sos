from fastapi.testclient import TestClient

from app import main
from app.schemas import DamageReportDraftResponse, DamageReportDraftSections


client = TestClient(main.app)


class FakeReportDraftGenerator:
    def generate(self, request):
        assert request.facts.amount == "500,000원"
        assert request.answers["financial_loss"] == "transfer"
        return DamageReportDraftResponse(
            sections=DamageReportDraftSections(
                damage_details="계좌이체를 했습니다.",
            ),
            generation_mode="ai",
            notice="확인된 사실만 정리했습니다.",
        )


def test_report_draft_endpoint_returns_editable_sections(monkeypatch) -> None:
    monkeypatch.setattr(main, "report_draft_generator", FakeReportDraftGenerator())

    response = client.post(
        "/api/report-draft",
        json={
            "situation": "victimized",
            "channels": ["social_trade"],
            "answers": {"financial_loss": "transfer"},
            "facts": {"amount": "500,000원"},
        },
    )

    assert response.status_code == 200
    assert response.json()["generation_mode"] == "ai"
    assert response.json()["sections"]["damage_details"] == "계좌이체를 했습니다."
    assert "report_reason" not in response.json()["sections"]
