import json

from app.schemas import AnalyzeRequest
from app.services import retrieval as retrieval_module
from app.services.retrieval import (
    KnowledgeRetriever,
    build_guidance_query,
    build_retrieval_query,
    guidance_topics_for,
)


def write_case_fixture(tmp_path, case_id: str, features: list[str]) -> None:
    source = {
        "case_id": case_id,
        "title": f"{case_id} 사례",
        "case_summary": f"{' '.join(features)} 관련 공식 자료 기반 사례입니다.",
        "flow": ["연락", "요구", "피해"],
        "features": features,
        "source_url": f"https://www.fsc.go.kr/{case_id}",
        "institution": "공식기관",
        "published_at": "2026-01-01",
        "source_type": "공식 수법 안내",
    }
    (tmp_path / f"{case_id}.json").write_text(
        json.dumps(source, ensure_ascii=False),
        encoding="utf-8",
    )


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
        "source_url": f"https://www.fsc.go.kr/{document_id}",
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
        "source_url": "https://www.fsc.go.kr/smishing",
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
    assert results[0].source_url == "https://www.fsc.go.kr/smishing"
    assert results[0].similarity > 0


def test_retriever_returns_one_result_per_official_source(tmp_path) -> None:
    source = {
        "source_url": "https://www.fsc.go.kr/smishing",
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
    assert results[0].source_url == "https://www.fsc.go.kr/smishing"


def test_retriever_uses_case_summary_instead_of_response_guidance(tmp_path) -> None:
    source = {
        "source_url": "https://www.fsc.go.kr/phishing",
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
        "source_url": "https://www.fsc.go.kr/evidence",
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
        "source_url": "https://www.fsc.go.kr/evidence",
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
    assert results[0].source_url == "https://www.fsc.go.kr/evidence"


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
        "source_url": "https://www.fsc.go.kr/smishing",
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


def test_guidance_query_does_not_add_bank_transfer_terms_for_cash_request() -> None:
    query = build_guidance_query(
        AnalyzeRequest(
            situation="suspicious",
            answers={"financial_loss": "cash_or_asset"},
            ocr_text="기관 직원에게 현금 전달",
        )
    )

    assert "현금 직접 전달 중단" in query
    assert "이체내역서 결제내역" not in query


def test_guidance_query_maps_structured_answers_to_specific_response_terms() -> None:
    query = build_guidance_query(
        AnalyzeRequest(
            situation="victimized",
            answers={
                "exposed_info": ["identity_document"],
                "device_status": "phone_abnormal",
                "trade_status": "delivery_missing",
            },
        )
    )

    assert "개인정보노출자 사고예방시스템" in query
    assert "휴대전화 재설정 초기화" in query
    assert "상품 미배송" in query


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
    write_case_fixture(tmp_path, "message_case", ["문자·메신저", "택배·배송", "링크"])
    write_case_fixture(tmp_path, "phone_case", ["전화", "금융기관 사칭", "송금"])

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
    assert "링크" in results[0].matched_features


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


def test_case_catalog_contains_expanded_official_patterns() -> None:
    cases = retrieval_module.load_case_records()
    case_ids = {case.case_id for case in cases}

    assert len(cases) >= 20
    assert "fsc_phone_hijacking_001" in case_ids
    assert "police_investment_fake_document_001" in case_ids
    assert "fsc_crypto_asset_001" in case_ids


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
    assert "전화 가로채기" in results[0].matched_features


def test_case_retriever_uses_structured_profile_to_separate_shared_link_patterns(tmp_path) -> None:
    write_case_fixture(tmp_path, "delivery", ["문자·메신저", "택배·배송", "링크"])
    write_case_fixture(tmp_path, "wedding", ["문자·메신저", "청첩장", "링크"])

    results = retrieval_module.CaseRetriever(tmp_path).search(
        AnalyzeRequest(
            situation="suspicious",
            channels=["message"],
            answers={"digital_action": ["link_clicked"]},
            ocr_text="택배 배송조회 링크를 받았습니다.",
        ),
        top_k=2,
    )

    assert [result.case_id for result in results] == ["delivery", "wedding"]
    assert "유인 수법 · 택배·배송" in results[0].matched_profile


def test_case_retriever_returns_no_case_for_channel_only_normal_input() -> None:
    results = retrieval_module.CaseRetriever().search(
        AnalyzeRequest(
            situation="suspicious",
            channels=["phone"],
            answers={
                "financial_loss": "none",
                "exposed_info": ["none"],
                "requested_action": ["none"],
            },
        ),
        top_k=3,
    )

    assert results == []


def test_contact_list_family_names_do_not_trigger_family_impersonation_cases() -> None:
    request = AnalyzeRequest(
        situation="victimized",
        channels=["phone"],
        answers={
            "financial_loss": "none",
            "exposed_info": ["none"],
            "requested_action": ["none"],
        },
        ocr_text=(
            "최근 통화 엄마 휴대전화 아빠 휴대전화 박준수 휴대전화 "
            "[전화번호] [전화번호]"
        ),
    )

    assert "가족·지인 사칭" not in retrieval_module.case_features_for(request)
    assert retrieval_module.CaseRetriever().search(request) == []


def test_family_terms_require_scam_context_before_matching_impersonation() -> None:
    request = AnalyzeRequest(
        situation="suspicious",
        channels=["message"],
        ocr_text="엄마라며 휴대폰이 고장났으니 비밀로 하고 급히 송금해달라고 했어요.",
    )

    assert "가족·지인 사칭" in retrieval_module.case_features_for(request)
    assert (
        retrieval_module.CaseRetriever().search(request)[0].case_id
        == "fsc_family_impersonation_001"
    )


def test_trade_harm_ocr_matches_missing_delivery_without_structured_trade_answer() -> None:
    request = AnalyzeRequest(
        situation="victimized",
        channels=["other"],
        answers={"financial_loss": "transfer"},
        ocr_text="대금을 보냈지만 상품이 오지 않고 판매자가 연락을 끊었어요.",
    )

    features = retrieval_module.case_features_for(request)
    assert "상품 미배송" in features
    assert "판매자 연락 두절" in features
    assert (
        retrieval_module.CaseRetriever().search(request)[0].case_id
        == "police_shopping_mall_001"
    )


def test_case_catalog_has_reviewed_structured_profiles() -> None:
    for path in retrieval_module.DEFAULT_CASES_DIR.glob("*.json"):
        source = json.loads(path.read_text(encoding="utf-8"))
        for case in source["cases"]:
            assert case["verified_at"]
            assert set(case["profile"]) == {
                "contact_channels",
                "impersonated_entities",
                "lures",
                "requested_actions",
                "outcomes",
            }
            assert any(case["profile"].values())
