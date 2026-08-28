from app.schemas import AnalyzeRequest
from app.services.llm_situation_summary import LunaSituationSummarizer, fallback_situation_summary


def test_fallback_summary_uses_only_confirmed_request_information() -> None:
    request = AnalyzeRequest(
        situation="suspicious",
        channels=["message"],
        answers={"requested_action": ["transfer_or_withdrawal"]},
        additional_info={"description": "검찰이라고 하며 안전계좌로 이체하라고 했어요."},
    )

    summary = fallback_situation_summary(request)

    assert "문자·메신저" in summary
    assert "송금" in summary
    assert "송금을 완료" not in summary


def test_luna_summary_falls_back_when_api_key_is_missing(monkeypatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    request = AnalyzeRequest(situation="suspicious", channels=["phone"])

    assert LunaSituationSummarizer().summarize(request) == fallback_situation_summary(request)
