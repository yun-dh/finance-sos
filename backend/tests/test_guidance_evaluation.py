import json
from pathlib import Path

from app.schemas import AnalyzeRequest
from app.services.retrieval import KnowledgeRetriever, guidance_topics_for


FIXTURE_PATH = Path(__file__).parent / "fixtures" / "guidance_retrieval_cases.json"


def load_cases() -> list[dict]:
    return json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))


def test_guidance_evaluation_fixture_has_thirty_cases() -> None:
    cases = load_cases()

    assert len(cases) == 30
    assert len({case["case_id"] for case in cases}) == 30
    assert all(case["expected_topics"] for case in cases)
    assert all(case["expected_chunk_ids"] for case in cases)
    assert all("forbidden_top_topics" in case for case in cases)
    assert all(isinstance(case["safety_critical"], bool) for case in cases)


def test_guidance_retrieval_meets_quality_gates() -> None:
    cases = load_cases()
    retriever = KnowledgeRetriever(include_for_guidance=True)
    top1_hits = 0
    top3_hits = 0
    safety_mismatches: list[str] = []

    for case in cases:
        request = AnalyzeRequest(**case["request"])
        topics = guidance_topics_for(request)
        assert set(case["expected_topics"]).issubset(topics), case["case_id"]
        results = retriever.search(
            case["query"],
            top_k=3,
            topics=topics,
            situation=request.situation,
        )
        result_ids = [result.chunk_id for result in results]
        expected = set(case["expected_chunk_ids"])
        top1_hits += bool(result_ids and result_ids[0] in expected)
        top3_hits += bool(expected & set(result_ids))
        if case["safety_critical"] and results:
            forbidden = set(case["forbidden_top_topics"])
            if forbidden & set(results[0].action_topics):
                safety_mismatches.append(case["case_id"])

    assert top1_hits / len(cases) >= 0.80, f"Top-1: {top1_hits}/{len(cases)}"
    assert top3_hits / len(cases) >= 0.90, f"Top-3: {top3_hits}/{len(cases)}"
    assert safety_mismatches == []


def test_specific_guidance_topic_does_not_fall_back_to_general_stop(
    tmp_path: Path,
) -> None:
    document = {
        "document_id": "general-only",
        "title": "일반 중단 안내",
        "institution": "공식기관",
        "source_url": "https://example.go.kr/general",
        "published_at": "2026-08-01",
        "verified_at": "2026-08-30",
        "guidance_chunks": [
            {
                "chunk_id": "general-only-1",
                "title": "일반 확인",
                "content": "추가 행동을 멈추고 공식 채널로 확인하세요.",
                "summary": "추가 행동 중단",
                "action_topics": ["general_stop"],
                "situations": ["suspicious"],
                "trigger_features": ["확인"],
                "steps": ["공식 채널 확인"],
                "contact": "",
            }
        ],
    }
    (tmp_path / "general.json").write_text(
        json.dumps(document, ensure_ascii=False),
        encoding="utf-8",
    )
    retriever = KnowledgeRetriever(tmp_path, include_for_guidance=True)

    assert retriever.search(
        "지급정지",
        topics=("transfer_stop",),
        situation="suspicious",
    ) == []
