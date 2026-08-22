import json
import re
from pathlib import Path

import pytest

from app.schemas import AnalyzeRequest
from app.services import retrieval as retrieval_module
from app.services.retrieval import (
    KnowledgeRetriever,
    build_guidance_query,
    build_retrieval_query,
    case_match_features_for,
    guidance_topics_for,
)


NEUTRAL_FRONTEND_OPTION_IDS = frozenset(
    {
        "none",
        "unknown",
        "not_sure",
        "not_installed",
        "no_payment",
        "no_abnormality",
        "no",
    }
)


def frontend_question_option_pairs() -> set[tuple[str, str]]:
    source_path = Path(__file__).resolve().parents[2] / "frontend" / "app" / "page.tsx"
    source = source_path.read_text(encoding="utf-8")
    question_source = source[
        source.index("const COMMON_QUESTIONS") : source.index("function answerValues")
    ]
    question_id_pattern = re.compile(r"\bid\s*:\s*'([^']+)'")
    option_pattern = re.compile(r"\{\s*id\s*:\s*'([^']+)'\s*,\s*label\s*:")
    option_blocks = list(
        re.finditer(r"\boptions\s*:\s*\[(.*?)\n\s*\]", question_source, re.DOTALL)
    )

    pairs: list[tuple[str, str]] = []
    for block in option_blocks:
        preceding_ids = list(question_id_pattern.finditer(question_source, 0, block.start()))
        assert preceding_ids, "Frontend options block has no question id"
        question_id = preceding_ids[-1].group(1)
        pairs.extend((question_id, option_id) for option_id in option_pattern.findall(block.group(1)))

    all_option_ids = option_pattern.findall(question_source)
    assert len(option_blocks) == question_source.count("options:"), "Unparsed frontend question"
    assert len(pairs) == len(all_option_ids), "Unparsed frontend question option"
    assert len(pairs) == len(set(pairs)), "Duplicate frontend question option pair"
    return set(pairs)


def test_case_match_features_follow_question_answer_ids() -> None:
    features = case_match_features_for(
        AnalyzeRequest(
            situation="victimized",
            channels=["phone", "app"],
            answers={
                "financial_loss": "transfer",
                "exposed_info": ["identity_document", "verification_code"],
                "requested_action": ["upfront_fee", "secrecy_or_isolation"],
                "caller_claim": "law_enforcement",
                "app_action": ["installed", "remote_control"],
            },
        )
    )

    assert features == (
        "channel.phone",
        "channel.app",
        "loss.transfer",
        "exposure.identity_document",
        "exposure.verification_code",
        "request.upfront_fee",
        "request.secrecy_or_isolation",
        "claim.law_enforcement",
        "app.installed",
        "app.remote_control",
    )


def test_case_match_features_ignore_neutral_and_unknown_answers() -> None:
    features = case_match_features_for(
        AnalyzeRequest(
            situation="suspicious",
            channels=["message"],
            answers={
                "financial_loss": "none",
                "exposed_info": ["none", "unknown"],
                "digital_action": ["none", "unknown"],
                "app_action": ["not_installed", "unknown"],
                "trade_status": ["no_payment", "unknown"],
                "device_status": "no_abnormality",
            },
        )
    )

    assert features == ("channel.message",)


def test_case_match_feature_labels_cover_allowed_features() -> None:
    assert set(retrieval_module.CASE_MATCH_FEATURE_LABELS) == retrieval_module.ALLOWED_CASE_MATCH_FEATURES


def test_frontend_question_options_exhaustively_follow_canonical_match_contract() -> None:
    frontend_pairs = frontend_question_option_pairs()
    neutral_pairs = {
        pair for pair in frontend_pairs if pair[1] in NEUTRAL_FRONTEND_OPTION_IDS
    }
    non_neutral_pairs = frontend_pairs - neutral_pairs
    backend_pairs = set(retrieval_module.CASE_ANSWER_MATCH_FEATURES)

    assert non_neutral_pairs == backend_pairs
    assert neutral_pairs.isdisjoint(backend_pairs)


def test_case_match_features_include_timing_and_information_delivery_answers() -> None:
    features = case_match_features_for(
        AnalyzeRequest(
            situation="suspicious",
            answers={
                "transaction_timing": "earlier",
                "info_delivery": ["entered_on_link", "photo_sent", "said_aloud"],
            },
        )
    )

    assert features == (
        "timing.earlier",
        "info_delivery.entered_on_link",
        "info_delivery.photo_sent",
        "info_delivery.said_aloud",
    )


def test_case_match_features_infer_explicit_first_person_completions_from_additional_info() -> None:
    features = case_match_features_for(
        AnalyzeRequest(
            situation="victimized",
            additional_info={
                "description": (
                    "저는 링크를 눌렀고 앱을 설치했어요. "
                    "제가 인증번호를 입력했고 송금했어요."
                )
            },
        )
    )

    assert features == (
        "digital.link_clicked",
        "app.installed",
        "loss.transfer",
        "exposure.verification_code",
    )


@pytest.mark.parametrize(
    ("additional_info", "ocr_text", "forbidden_feature"),
    [
        (
            {"description": "송금했다고 문자가 왔지만 저는 송금하지 않았어요."},
            "",
            "loss.transfer",
        ),
        ({"description": "앱을 설치했냐고 물었습니다."}, "", "app.installed"),
        (
            {"description": '"제가 송금했어요"라고 문자가 왔습니다.'},
            "",
            "loss.transfer",
        ),
        ({}, "송금했나요?", "loss.transfer"),
    ],
    ids=["negated", "question", "quoted-attribution", "raw-ocr"],
)
def test_case_match_features_reject_nonaffirmative_or_ocr_completion_text(
    additional_info: dict[str, str],
    ocr_text: str,
    forbidden_feature: str,
) -> None:
    features = case_match_features_for(
        AnalyzeRequest(
            situation="suspicious",
            additional_info=additional_info,
            ocr_text=ocr_text,
        )
    )

    assert forbidden_feature not in features


def write_case_fixture(
    tmp_path,
    case_id: str,
    features: list[str],
    match_features: list[str] | None = None,
) -> None:
    source = {
        "case_id": case_id,
        "title": f"{case_id} 사례",
        "case_summary": f"{' '.join(features)} 관련 공식 자료 기반 사례입니다.",
        "flow": ["연락", "요구", "피해"],
        "features": features,
        "source_url": f"https://official.example/{case_id}",
        "institution": "공식기관",
        "published_at": "2026-01-01",
        "source_type": "공식 수법 안내",
    }
    if match_features is not None:
        source["match_features"] = match_features
    (tmp_path / f"{case_id}.json").write_text(
        json.dumps(source, ensure_ascii=False),
        encoding="utf-8",
    )


def test_case_loader_reads_valid_match_features(tmp_path) -> None:
    write_case_fixture(
        tmp_path,
        "matched",
        ["전화", "수사기관 사칭", "송금"],
        ["channel.phone", "claim.law_enforcement", "request.transfer_or_withdrawal"],
    )

    case = retrieval_module.load_case_records(tmp_path, require_match_features=True)[0]

    assert case.match_features == (
        "channel.phone",
        "claim.law_enforcement",
        "request.transfer_or_withdrawal",
    )


def test_case_loader_rejects_unknown_match_feature_when_required(tmp_path, caplog) -> None:
    write_case_fixture(tmp_path, "invalid", ["전화"], ["channel.phone", "unknown.value"])

    cases = retrieval_module.load_case_records(tmp_path, require_match_features=True)

    assert cases == []
    assert "unknown.value" in caplog.text


def test_case_loader_filters_and_warns_for_unknown_match_features_in_non_strict_mode(
    tmp_path,
    caplog,
) -> None:
    write_case_fixture(
        tmp_path,
        "mixed_match_features",
        ["문자·메신저", "링크"],
        ["channel.message", "unknown.mixed", "digital.link_clicked"],
    )

    case = retrieval_module.load_case_records(tmp_path)[0]

    assert case.match_features == ("channel.message", "digital.link_clicked")
    assert "mixed_match_features" in caplog.text
    assert "unknown.mixed" in caplog.text


def test_case_loader_uses_legacy_fallback_when_all_non_strict_match_features_are_unknown(
    tmp_path,
    caplog,
) -> None:
    write_case_fixture(
        tmp_path,
        "invalid_only_match_features",
        ["문자·메신저", "링크"],
        ["unknown.only"],
    )

    case = retrieval_module.load_case_records(tmp_path)[0]
    results = retrieval_module.CaseRetriever(tmp_path).search(
        AnalyzeRequest(
            situation="suspicious",
            channels=["message"],
            answers={"digital_action": ["link_clicked"]},
        )
    )

    assert case.match_features == ()
    assert [result.case_id for result in results] == ["invalid_only_match_features"]
    assert results[0].matched_features == ("문자·메신저", "링크")
    assert "invalid_only_match_features" in caplog.text
    assert "unknown.only" in caplog.text


def test_case_loader_rejects_missing_or_empty_match_features_when_required(tmp_path, caplog) -> None:
    write_case_fixture(tmp_path, "missing_metadata", ["전화"])
    write_case_fixture(tmp_path, "empty_metadata", ["전화"], [])

    cases = retrieval_module.load_case_records(tmp_path, require_match_features=True)

    assert cases == []
    assert "missing_metadata" in caplog.text
    assert "empty_metadata" in caplog.text
    assert "<empty>" in caplog.text


def test_case_loader_keeps_legacy_fixture_without_match_features(tmp_path) -> None:
    write_case_fixture(tmp_path, "legacy", ["문자·메신저", "링크"])

    case = retrieval_module.load_case_records(tmp_path)[0]

    assert case.match_features == ()


def write_guidance_fixture(
    tmp_path,
    *,
    document_id: str,
    topic: str,
    situations: list[str],
    content: str,
) -> None:
    source = {
        "document_id": document_id,
        "title": f"{document_id} 안내",
        "institution": "공식기관",
        "source_url": f"https://official.example/{document_id}",
        "verified_at": "2026-08-09",
        "guidance_chunks": [
            {
                "chunk_id": "guidance",
                "action_topics": [topic],
                "situations": situations,
                "trigger_features": content.split(),
                "summary": content,
                "content": content,
                "steps": [content],
            }
        ],
    }
    (tmp_path / f"{document_id}.json").write_text(
        json.dumps(source, ensure_ascii=False), encoding="utf-8"
    )


def test_retrieval_query_combines_answers_and_masked_ocr() -> None:
    request = AnalyzeRequest(
        situation="suspicious",
        channels=["message"],
        answers={
            "requested_action": ["app_or_remote", "transfer_or_withdrawal"],
            "caller_claim": "financial_institution",
        },
        additional_info={"phone": "010-1234-5678"},
        ocr_text="안전계좌로 송금하고 앱을 설치하라는 링크입니다.",
    )

    query = build_retrieval_query(request)

    assert "문자·메신저" in query
    assert "앱 설치·원격제어" in query
    assert "금융기관" in query
    assert "안전계좌" in query
    assert "010-1234-5678" not in query


def test_retriever_returns_matching_official_document(tmp_path) -> None:
    source = {
        "source_url": "https://official.example/smishing",
        "institution": "공식기관",
        "title": "스미싱 대응 안내",
        "published_at": "2026-01-01",
        "content": [
            "출처가 불분명한 링크와 악성 앱 설치를 요구하는 문자를 주의하세요.",
            "피해가 의심되면 공식 상담 창구에 신고하세요.",
        ],
    }
    (tmp_path / "smishing.json").write_text(
        json.dumps(source, ensure_ascii=False),
        encoding="utf-8",
    )

    retriever = KnowledgeRetriever(tmp_path)
    results = retriever.search("링크 악성 앱 설치 문자", top_k=1)

    assert len(results) == 1
    assert results[0].title == "스미싱 대응 안내"
    assert results[0].source_url == "https://official.example/smishing"
    assert results[0].similarity > 0


def test_retriever_returns_one_result_per_official_source(tmp_path) -> None:
    source = {
        "source_url": "https://official.example/smishing",
        "institution": "공식기관",
        "title": "스미싱·큐싱 공격 대응",
        "content": [
            "출처가 불분명한 링크를 포함한 스미싱 문자를 주의하세요.",
            "스미싱은 악성 앱 설치를 유도할 수 있으므로 큐싱 QR코드도 주의하세요.",
        ],
    }
    (tmp_path / "smishing.json").write_text(
        json.dumps(source, ensure_ascii=False),
        encoding="utf-8",
    )

    retriever = KnowledgeRetriever(tmp_path)
    results = retriever.search("스미싱 링크 악성 앱 설치 큐싱 QR코드", top_k=3)

    assert len(results) == 1
    assert results[0].source_url == "https://official.example/smishing"


def test_retriever_uses_case_summary_instead_of_response_guidance(tmp_path) -> None:
    source = {
        "source_url": "https://official.example/phishing",
        "institution": "공식기관",
        "title": "기관 사칭 송금 유도 사례",
        "case_summary": "기관을 사칭해 긴급함을 강조하고 송금을 유도하는 유형입니다.",
        "content": [
            "은행을 사칭해 안전계좌로 송금하라고 요구하는 사례입니다.",
            "피해가 의심되면 금융회사에 지급정지를 문의하세요.",
        ],
    }
    (tmp_path / "phishing.json").write_text(
        json.dumps(source, ensure_ascii=False),
        encoding="utf-8",
    )

    retriever = KnowledgeRetriever(tmp_path)
    results = retriever.search("기관 사칭 안전계좌 송금", top_k=1)

    assert len(results) == 1
    assert results[0].description == source["case_summary"]


def test_retriever_excludes_documents_not_marked_as_similar_cases(tmp_path) -> None:
    source = {
        "source_url": "https://official.example/evidence",
        "institution": "공식기관",
        "title": "피해 신고 증빙자료 안내",
        "include_in_similar_cases": False,
        "content": [
            "이체내역서와 메신저 대화내역을 준비해 피해 신고를 진행하세요.",
        ],
    }
    (tmp_path / "evidence.json").write_text(
        json.dumps(source, ensure_ascii=False),
        encoding="utf-8",
    )

    retriever = KnowledgeRetriever(tmp_path)
    results = retriever.search("이체내역서 메신저 대화내역 피해 신고", top_k=3)

    assert results == []


def test_guidance_retriever_can_include_documents_excluded_from_similar_cases(tmp_path) -> None:
    source = {
        "source_url": "https://official.example/evidence",
        "institution": "공식기관",
        "title": "피해 신고 증빙자료 안내",
        "include_in_similar_cases": False,
        "case_summary": "이체내역서와 메신저 대화 등 신고 증빙자료를 준비하는 안내입니다.",
        "content": [
            "신분증, 이체내역서, 메신저 대화내역을 준비하세요.",
        ],
    }
    (tmp_path / "evidence.json").write_text(
        json.dumps(source, ensure_ascii=False),
        encoding="utf-8",
    )

    retriever = KnowledgeRetriever(tmp_path, include_for_guidance=True)
    results = retriever.search("이체내역서 신고 증빙자료", top_k=1)

    assert len(results) == 1
    assert results[0].source_url == "https://official.example/evidence"


def test_guidance_search_filters_by_topic_and_situation(tmp_path) -> None:
    write_guidance_fixture(
        tmp_path,
        document_id="transfer",
        topic="transfer_stop",
        situations=["victimized"],
        content="송금 완료 후 지급정지를 요청한다.",
    )
    write_guidance_fixture(
        tmp_path,
        document_id="malware",
        topic="malicious_app",
        situations=["victimized"],
        content="원격제어 악성 앱을 중단하고 기기를 점검한다.",
    )

    results = KnowledgeRetriever(tmp_path, include_for_guidance=True).search(
        "송금 완료 원격제어",
        top_k=3,
        topics=("malicious_app",),
        situation="victimized",
    )

    assert [result.document_id for result in results] == ["malware"]


def test_guidance_search_uses_general_stop_only_when_specific_topic_is_missing(tmp_path) -> None:
    write_guidance_fixture(
        tmp_path,
        document_id="general",
        topic="general_stop",
        situations=["suspicious", "victimized"],
        content="추가 행동을 중단하고 공식 기관에 확인한다.",
    )

    results = KnowledgeRetriever(tmp_path, include_for_guidance=True).search(
        "처음 보는 요청",
        topics=("investment_crypto",),
        situation="suspicious",
    )

    assert results[0].document_id == "general"


def test_legacy_unfiltered_search_keeps_tfidf_similarity_semantics(tmp_path) -> None:
    source = {
        "source_url": "https://official.example/smishing",
        "institution": "공식기관",
        "title": "스미싱 대응 안내",
        "published_at": "2026-01-01",
        "content": [
            "출처가 불분명한 링크와 악성 앱 설치를 요구하는 문자를 주의하세요.",
            "피해가 의심되면 공식 상담 창구에 신고하세요.",
        ],
    }
    (tmp_path / "smishing.json").write_text(
        json.dumps(source, ensure_ascii=False),
        encoding="utf-8",
    )

    retriever = KnowledgeRetriever(tmp_path)
    results = retriever.search("스미싱 링크", top_k=1)

    assert results[0].similarity > 0


def test_guidance_query_adds_concrete_victim_response_terms() -> None:
    query = build_guidance_query(
        AnalyzeRequest(
            situation="victimized",
            answers={
                "financial_loss": "transfer",
                "exposed_info": ["credentials"],
                "app_action": ["remote_control"],
            },
        )
    )

    assert "지급정지" in query
    assert "이체내역서" in query
    assert "비밀번호" in query
    assert "원격제어" in query


def test_guidance_topics_cover_combined_victim_actions() -> None:
    topics = guidance_topics_for(
        AnalyzeRequest(
            situation="victimized",
            answers={
                "financial_loss": "transfer",
                "exposed_info": ["verification_code", "identity_document"],
                "app_action": ["remote_control"],
            },
        )
    )

    assert topics == (
        "transfer_stop",
        "credential_exposure",
        "identity_exposure",
        "malicious_app",
        "police_evidence",
    )


def test_guidance_topics_use_ocr_for_investment_and_voucher_signals() -> None:
    topics = guidance_topics_for(
        AnalyzeRequest(
            situation="suspicious",
            ocr_text="투자리딩방에서 원금 보장을 약속하며 상품권 핀번호를 요구했습니다.",
        )
    )

    assert "investment_crypto" in topics
    assert "cash_voucher" in topics


def test_guidance_topics_cover_multi_topic_requested_actions() -> None:
    topics = guidance_topics_for(
        AnalyzeRequest(
            situation="suspicious",
            answers={
                "requested_action": [
                    "transfer_or_withdrawal",
                    "info_or_code",
                    "app_or_remote",
                    "secrecy_or_isolation",
                ],
                "digital_action": ["app_downloaded"],
            },
        )
    )

    assert topics == (
        "transfer_stop",
        "credential_exposure",
        "identity_exposure",
        "malicious_app",
        "smishing_quishing",
        "impersonation_verification",
    )


def test_guidance_topics_use_masked_additional_description() -> None:
    topics = guidance_topics_for(
        AnalyzeRequest(
            situation="victimized",
            additional_info={"description": "내 명의로 모르는 계좌와 휴대폰이 개통됐어요."},
        )
    )

    assert "identity_exposure" in topics
    assert "police_evidence" in topics


def test_guidance_topics_preserve_legacy_prototype_answers() -> None:
    topics = guidance_topics_for(
        AnalyzeRequest(
            situation="suspicious",
            answers={
                "transfer": "네, 보냈어요",
                "personal_info": "네, 입력했어요",
            },
        )
    )

    assert topics == (
        "transfer_stop",
        "credential_exposure",
        "identity_exposure",
    )


def test_guidance_topics_fall_back_to_general_stop() -> None:
    topics = guidance_topics_for(
        AnalyzeRequest(
            situation="suspicious",
            answers={},
        )
    )

    assert topics == ("general_stop",)


def test_case_fixture_contains_structured_flow_and_features() -> None:
    loader = getattr(retrieval_module, "load_case_records", None)
    assert loader is not None

    cases = loader()

    assert cases
    assert all(case.case_id and case.case_summary for case in cases)
    assert all(case.flow and case.features for case in cases)


def test_case_retriever_prefers_matching_channel_and_actions(tmp_path) -> None:
    write_case_fixture(
        tmp_path,
        "message_case",
        ["문자·메신저", "택배·배송", "링크"],
        ["channel.message", "claim.delivery_or_public", "digital.link_clicked"],
    )
    write_case_fixture(
        tmp_path,
        "phone_case",
        ["전화", "금융기관 사칭", "송금"],
        ["channel.phone", "claim.financial_institution", "request.transfer_or_withdrawal"],
    )

    retriever_cls = getattr(retrieval_module, "CaseRetriever", None)
    assert retriever_cls is not None

    results = retriever_cls(tmp_path).search(
        AnalyzeRequest(
            situation="suspicious",
            channels=["message"],
            answers={"digital_action": ["link_clicked"]},
            ocr_text="택배 배송조회 링크를 눌렀어요.",
        ),
        top_k=1,
    )

    assert results[0].case_id == "message_case"
    assert "문자·메신저" in results[0].matched_features
    assert "링크 클릭" in results[0].matched_features


def test_case_retriever_returns_no_case_for_channel_and_neutral_answers_only(tmp_path) -> None:
    write_case_fixture(
        tmp_path,
        "message_case",
        ["문자·메신저", "링크"],
        ["channel.message", "digital.link_clicked"],
    )

    results = retrieval_module.CaseRetriever(tmp_path).search(
        AnalyzeRequest(
            situation="suspicious",
            channels=["message"],
            answers={"digital_action": ["none"], "financial_loss": "none"},
        )
    )

    assert results == []


def test_case_retriever_does_not_reduce_unrepresentable_canonical_answer_to_legacy_channel(
    tmp_path,
) -> None:
    write_case_fixture(
        tmp_path,
        "legacy_message_case",
        ["문자·메신저"],
    )

    results = retrieval_module.CaseRetriever(tmp_path).search(
        AnalyzeRequest(
            situation="suspicious",
            channels=["message"],
            answers={"device_status": "phone_abnormal"},
        )
    )

    assert results == []


def test_case_retriever_deduplicates_canonical_match_reasons_in_metadata_order(tmp_path) -> None:
    write_case_fixture(
        tmp_path,
        "duplicate_metadata_case",
        ["문자·메신저", "링크"],
        [
            "channel.message",
            "digital.link_clicked",
            "channel.message",
            "digital.link_clicked",
        ],
    )

    results = retrieval_module.CaseRetriever(tmp_path).search(
        AnalyzeRequest(
            situation="suspicious",
            channels=["message"],
            answers={"digital_action": ["link_clicked"]},
        )
    )

    assert results[0].matched_features == ("문자·메신저", "링크 클릭")


def test_case_retriever_drops_weak_channel_only_matches(tmp_path) -> None:
    write_case_fixture(tmp_path, "strong_case", ["문자·메신저", "택배·배송", "링크"])
    write_case_fixture(tmp_path, "weak_case", ["문자·메신저", "전화", "송금"])

    retriever_cls = getattr(retrieval_module, "CaseRetriever", None)
    assert retriever_cls is not None

    results = retriever_cls(tmp_path).search(
        AnalyzeRequest(
            situation="suspicious",
            channels=["message"],
            answers={"digital_action": ["link_clicked"]},
            ocr_text="택배 배송조회 링크를 눌렀어요.",
        ),
        top_k=3,
    )

    assert [result.case_id for result in results] == ["strong_case"]


def test_case_catalog_has_canonical_match_features_for_all_official_cases() -> None:
    cases = retrieval_module.load_case_records(require_match_features=True)

    assert len(cases) == 24
    assert len({case.case_id for case in cases}) == 24
    assert all(case.match_features for case in cases)
    assert all(
        set(case.match_features) <= retrieval_module.ALLOWED_CASE_MATCH_FEATURES
        for case in cases
    )


def test_case_catalog_omits_features_unsupported_by_official_case_text() -> None:
    cases_by_id = {
        case.case_id: case
        for case in retrieval_module.load_case_records(require_match_features=True)
    }

    unsupported_features = {
        "kisa_quishing_qr_001": ("digital.qr_scanned", "request.info_or_code"),
        "kisa_smishing_delivery_001": ("request.info_or_code",),
        "police_malicious_app_001": ("request.info_or_code",),
        "fsc_fake_payment_remote_001": ("request.info_or_code",),
        "fsc_crypto_asset_001": (
            "claim.financial_institution",
            "request.transfer_or_withdrawal",
        ),
        "police_investment_openchat_hts_001": ("request.app_or_remote",),
    }

    for case_id, features in unsupported_features.items():
        assert all(feature not in cases_by_id[case_id].match_features for feature in features)


def test_case_retriever_finds_phone_hijacking_pattern_from_ocr() -> None:
    retriever = retrieval_module.CaseRetriever()
    results = retriever.search(
        AnalyzeRequest(
            situation="suspicious",
            channels=["message"],
            answers={"digital_action": ["link_clicked"], "app_action": ["installed"]},
            ocr_text="간편대출 본인인증 링크에서 앱을 설치했고 전화가 가로채졌어요.",
        ),
        top_k=1,
    )

    assert results[0].case_id == "fsc_phone_hijacking_001"
    assert "앱 설치" in results[0].matched_features


@pytest.mark.parametrize(
    ("analysis_request", "expected_case_ids"),
    [
        (
            AnalyzeRequest(
                situation="suspicious",
                channels=["phone"],
                answers={
                    "caller_claim": "law_enforcement",
                    "requested_action": ["transfer_or_withdrawal", "secrecy_or_isolation"],
                },
                additional_info={"description": "안전계좌로 옮기라고 했어요."},
            ),
            {"fsc_safety_account_001", "police_government_impersonation_001"},
        ),
        (
            AnalyzeRequest(
                situation="suspicious",
                channels=["message", "app"],
                answers={
                    "digital_action": ["link_clicked", "app_downloaded"],
                    "app_action": ["installed", "remote_control"],
                    "caller_claim": "delivery_or_public",
                },
                ocr_text="우편물 확인 링크에서 앱을 설치하라고 했어요.",
            ),
            {"police_malicious_app_001", "fsc_phone_hijacking_001"},
        ),
        (
            AnalyzeRequest(
                situation="victimized",
                channels=["social_trade"],
                answers={
                    "caller_claim": "trade_seller",
                    "trade_status": [
                        "payment_sent",
                        "seller_off_platform",
                        "delivery_missing",
                        "seller_disappeared",
                    ],
                    "financial_loss": "transfer",
                },
            ),
            {"police_direct_trade_001", "police_shopping_mall_001"},
        ),
        (
            AnalyzeRequest(
                situation="victimized",
                channels=["message", "social_trade"],
                answers={
                    "caller_claim": "loan_or_investment",
                    "financial_loss": "cash_or_asset",
                    "requested_action": ["transfer_or_withdrawal"],
                },
                additional_info={"description": "투자 손실을 복구해준다며 코인을 보내라고 했어요."},
            ),
            {"police_investment_loss_recovery_001", "fsc_crypto_asset_001"},
        ),
    ],
    ids=[
        "institution-transfer",
        "link-malicious-app",
        "online-trade",
        "investment-recovery-crypto",
    ],
)
def test_real_question_combinations_return_expected_cases_in_top_three(
    analysis_request: AnalyzeRequest,
    expected_case_ids: set[str],
) -> None:
    results = retrieval_module.CaseRetriever().search(analysis_request, top_k=3)
    actual_ids = {result.case_id for result in results}

    print([(result.case_id, list(result.matched_features)) for result in results])

    assert actual_ids & expected_case_ids
    assert all(result.matched_features for result in results)
    assert all(
        "." not in feature and any("가" <= character <= "힣" for character in feature)
        for result in results
        for feature in result.matched_features
    )
