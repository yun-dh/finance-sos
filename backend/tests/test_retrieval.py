import json

import pytest

from app.schemas import AnalyzeRequest
from app.services.case_profile import CaseProfile
from app.services import retrieval as retrieval_module
from app.services.retrieval import (
    CaseRetriever,
    KnowledgeRetriever,
    build_guidance_query,
    build_retrieval_query,
    case_profile_for,
    guidance_topics_for,
)


def write_case_fixture(tmp_path, case_id: str, features: list[str]) -> None:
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


def test_case_retriever_accepts_a_verified_profile_supplement(tmp_path) -> None:
    write_case_fixture(tmp_path, "loan", ["대출 사기"])
    source = json.loads((tmp_path / "loan.json").read_text(encoding="utf-8"))
    source["profile"] = {
        "fraud_family": ["loan_fraud"],
        "impersonated_entity": ["loan_provider"],
        "lure": [], "contact_channels": [], "requested_actions": [],
        "attack_techniques": [], "target_assets": [], "payment_methods": [],
        "victim_actions": [], "compromise_states": [], "urgency_tactics": [],
    }
    (tmp_path / "loan.json").write_text(json.dumps(source, ensure_ascii=False), encoding="utf-8")

    from app.services.retrieval import CaseRetriever
    results = CaseRetriever(tmp_path).search(
        AnalyzeRequest(situation="suspicious", additional_info={"description": "대출 안내를 받았어요"}),
        query_profile=CaseProfile(fraud_family=("loan_fraud",), impersonated_entity=("loan_provider",)),
    )

    assert results
    assert results[0].case_id == "loan"


def test_case_retriever_rejects_a_conflicting_fraud_family_even_with_strong_features(tmp_path) -> None:
    write_case_fixture(tmp_path, "wrong_family", ["문자·메신저", "링크", "앱 설치·원격제어"])
    source = json.loads((tmp_path / "wrong_family.json").read_text(encoding="utf-8"))
    source["profile"] = {
        "fraud_family": ["family_impersonation"],
        "impersonated_entity": [],
        "lure": [],
        "contact_channels": ["sms"],
        "requested_actions": ["install_app"],
        "attack_techniques": ["malicious_app"],
        "target_assets": [],
        "payment_methods": [],
        "victim_actions": [],
        "compromise_states": [],
        "urgency_tactics": [],
    }
    (tmp_path / "wrong_family.json").write_text(
        json.dumps(source, ensure_ascii=False), encoding="utf-8"
    )

    results = retrieval_module.CaseRetriever(tmp_path).search(
        AnalyzeRequest(
            situation="suspicious",
            channels=["message"],
            answers={"requested_action": ["app_or_remote"]},
            ocr_text="링크를 눌러 앱을 설치하라고 했어요.",
        ),
        query_profile=CaseProfile(
            fraud_family=("malicious_app",),
            requested_actions=("install_app",),
            attack_techniques=("malicious_app",),
        ),
    )

    assert results == []


def test_retriever_returns_loan_repayment_case_for_law_enforcement_impersonation() -> None:
    request = AnalyzeRequest(
        situation="suspicious",
        channels=["phone"],
        answers={
            "caller_claim": "law_enforcement",
            "requested_action": ["loan_repayment", "info_or_code"],
        },
    )

    results = CaseRetriever().search(
        request,
        query_profile=case_profile_for(request),
    )

    assert results
    assert results[0].case_id == "police_loan_impersonation_001"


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


def test_guidance_search_does_not_substitute_general_for_a_specific_topic(tmp_path) -> None:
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

    assert results == []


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


def test_case_retriever_drops_partial_feature_matches_below_confidence_threshold(tmp_path) -> None:
    write_case_fixture(
        tmp_path,
        "partial_case",
        [
            "문자·메신저", "링크", "송금", "개인정보·인증정보", "금융기관 사칭",
            "안전계좌", "앱 설치·원격제어", "대출·수수료", "가상자산", "택배·배송",
            "가족·지인 사칭", "수사기관 사칭",
        ],
    )

    results = retrieval_module.CaseRetriever(tmp_path).search(
        AnalyzeRequest(
            situation="suspicious",
            channels=["message"],
            answers={"digital_action": ["link_clicked"]},
        ),
        top_k=3,
    )

    assert results == []


@pytest.mark.parametrize(
    ("analyze_request", "query_profile"),
    [
        (
            AnalyzeRequest(
                situation="victimized",
                channels=["message"],
                answers={
                    "financial_loss": "transfer",
                    "exposed_info": ["none"],
                    "requested_action": [
                        "transfer_or_withdrawal",
                        "secrecy_or_isolation",
                    ],
                    "caller_claim": "family_or_friend",
                },
                ocr_text=(
                    "엄마 휴대폰이 고장났어. 통화는 안 되고 급하니 "
                    "이 계좌로 송금해줘."
                ),
            ),
            CaseProfile(
                fraud_family=("family_impersonation",),
                impersonated_entity=("family_or_friend",),
                requested_actions=("transfer_money",),
            ),
        ),
        (
            AnalyzeRequest(
                situation="suspicious",
                channels=["social_trade"],
                answers={
                    "financial_loss": "none",
                    "exposed_info": ["none"],
                    "requested_action": ["transfer_or_withdrawal"],
                    "caller_claim": "unknown",
                    "trade_status": ["no_payment"],
                },
                ocr_text=(
                    "SNS에서 몇 달간 친분을 쌓은 사람이 해외 체류비를 "
                    "보내달라고 했어요."
                ),
            ),
            CaseProfile(
                fraud_family=("romance_scam",),
                impersonated_entity=("romance_profile",),
                lure=("relationship",),
                requested_actions=("transfer_money",),
            ),
        ),
        (
            AnalyzeRequest(
                situation="suspicious",
                channels=["email"],
                answers={
                    "financial_loss": "none",
                    "exposed_info": ["none"],
                    "requested_action": ["none"],
                    "digital_action": ["attachment_opened"],
                    "caller_claim": "unknown",
                },
                ocr_text=(
                    "채용 담당자의 이력서 검토 요청 이메일에서 "
                    "첨부파일을 열었어요."
                ),
            ),
            CaseProfile(
                fraud_family=("malware_delivery",),
                lure=("job_offer",),
                requested_actions=("click_link",),
            ),
        ),
        (
            AnalyzeRequest(
                situation="suspicious",
                channels=["phone"],
                answers={
                    "financial_loss": "none",
                    "exposed_info": ["none"],
                    "requested_action": ["transfer_or_withdrawal"],
                    "caller_claim": "delivery_or_public",
                },
                ocr_text=(
                    "공공기관 직원이라며 행사 물품을 대신 구매하고 "
                    "지정 계좌로 보내달라고 했어요."
                ),
            ),
            CaseProfile(
                fraud_family=("online_trade_fraud",),
                impersonated_entity=("public_agency",),
                requested_actions=("purchase_product", "transfer_money"),
            ),
        ),
    ],
)
def test_case_retriever_defers_sparse_profile_inputs_to_external_fallback(
    analyze_request: AnalyzeRequest,
    query_profile: CaseProfile,
) -> None:
    results = retrieval_module.CaseRetriever().search(
        analyze_request, top_k=3, query_profile=query_profile
    )

    assert results == []


def test_case_retriever_returns_no_case_for_unpaid_in_platform_trade() -> None:
    results = retrieval_module.CaseRetriever().search(
        AnalyzeRequest(
            situation="suspicious",
            channels=["social_trade"],
            answers={
                "financial_loss": "none",
                "exposed_info": ["none"],
                "requested_action": ["none"],
                "caller_claim": "trade_seller",
                "trade_status": ["no_payment"],
            },
        ),
        top_k=3,
    )

    assert results == []


def test_case_catalog_contains_expanded_official_patterns() -> None:
    cases = retrieval_module.load_case_records()
    case_ids = {case.case_id for case in cases}

    assert len(cases) >= 20
    assert "fsc_phone_hijacking_001" not in case_ids
    assert "police_malicious_app_001" in case_ids
    assert "police_investment_fake_document_001" in case_ids
    assert "fsc_crypto_asset_001" in case_ids


def test_case_retriever_does_not_return_quarantined_phone_hijacking_case() -> None:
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

    assert all(result.case_id != "fsc_phone_hijacking_001" for result in results)
