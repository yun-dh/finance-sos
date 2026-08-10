import json

import pytest
from pathlib import Path

from app.services.knowledge_catalog import (
    ALLOWED_GUIDANCE_TOPICS,
    CatalogValidationError,
    load_knowledge_catalog,
    validate_knowledge_catalog,
)


KNOWLEDGE_DIR = Path(__file__).resolve().parents[1] / "data" / "knowledge"


def test_loads_atomic_guidance_chunks(tmp_path) -> None:
    source = {
        "document_id": "official_transfer",
        "title": "송금 피해 대응",
        "institution": "공식기관",
        "source_url": "https://www.fsc.go.kr/test-fixture/transfer",
        "published_at": "2026-01-01",
        "verified_at": "2026-08-09",
        "guidance_chunks": [
            {
                "chunk_id": "payment_stop",
                "action_topics": ["transfer_stop"],
                "situations": ["victimized"],
                "trigger_features": ["송금 완료", "계좌이체"],
                "summary": "송금 직후 지급정지 확인",
                "content": "거래 금융회사에 피해 사실을 알린다.",
                "steps": ["거래 금융회사 공식 고객센터에 연락한다."],
                "contact": "1394",
            }
        ],
    }
    (tmp_path / "transfer.json").write_text(
        json.dumps(source, ensure_ascii=False), encoding="utf-8"
    )

    chunks, issues = load_knowledge_catalog(tmp_path)

    assert issues == []
    assert chunks[0].chunk_id == "official_transfer:payment_stop"
    assert chunks[0].action_topics == ("transfer_stop",)
    assert chunks[0].situations == ("victimized",)
    assert chunks[0].steps == ("거래 금융회사 공식 고객센터에 연락한다.",)
    assert chunks[0].contact == "1394"


def test_legacy_content_array_remains_readable(tmp_path) -> None:
    source = {
        "title": "기존 문서",
        "institution": "공식기관",
        "source_url": "https://www.fsc.go.kr/test-fixture/legacy",
        "content": ["기존 문단도 읽을 수 있어야 한다."],
    }
    (tmp_path / "legacy.json").write_text(
        json.dumps(source, ensure_ascii=False), encoding="utf-8"
    )

    chunks, issues = load_knowledge_catalog(tmp_path)

    assert issues == []
    assert chunks[0].chunk_id == "legacy-0"
    assert chunks[0].action_topics == ()
    assert chunks[0].steps == ()


def test_invalid_new_schema_document_adds_issue_and_skips_file(tmp_path) -> None:
    source = {
        "document_id": "official_transfer",
        "guidance_chunks": [],
    }
    (tmp_path / "invalid_document.json").write_text(
        json.dumps(source, ensure_ascii=False), encoding="utf-8"
    )

    chunks, issues = load_knowledge_catalog(tmp_path)

    assert chunks == []
    assert len(issues) == 1
    assert issues[0].code == "missing_document_fields"


def test_invalid_new_schema_chunk_adds_issue_and_skips_only_bad_chunk(tmp_path) -> None:
    source = {
        "document_id": "official_transfer",
        "title": "송금 피해 대응",
        "institution": "공식기관",
        "source_url": "https://www.fsc.go.kr/test-fixture/transfer",
        "verified_at": "2026-08-09",
        "guidance_chunks": [
            {
                "chunk_id": "valid_chunk",
                "action_topics": ["transfer_stop"],
                "situations": ["victimized"],
                "trigger_features": ["송금 완료"],
                "summary": "유효한 청크",
                "content": "거래 금융회사에 연락한다.",
                "steps": ["공식 고객센터로 연락"],
            },
            {
                "chunk_id": "invalid_chunk",
                "action_topics": ["transfer_stop"],
                "situations": ["victimized"],
                "trigger_features": ["송금 완료"],
                "summary": "누락된 단계",
                "content": "단계가 비어 있다.",
                "steps": [],
            },
        ],
    }
    (tmp_path / "mixed.json").write_text(
        json.dumps(source, ensure_ascii=False), encoding="utf-8"
    )

    chunks, issues = load_knowledge_catalog(tmp_path)

    assert [chunk.chunk_id for chunk in chunks] == ["official_transfer:valid_chunk"]
    assert len(issues) == 1
    assert issues[0].code == "missing_chunk_fields"


def test_guidance_chunks_wrong_container_adds_issue_and_skips_file(tmp_path) -> None:
    source = {
        "document_id": "official_transfer",
        "title": "송금 피해 대응",
        "institution": "공식기관",
        "source_url": "https://www.fsc.go.kr/test-fixture/transfer",
        "verified_at": "2026-08-09",
        "guidance_chunks": {"chunk_id": "not-a-list"},
        "content": ["이 레거시 문단으로 폴백하면 안 된다."],
    }
    (tmp_path / "wrong_container.json").write_text(
        json.dumps(source, ensure_ascii=False), encoding="utf-8"
    )

    chunks, issues = load_knowledge_catalog(tmp_path)

    assert chunks == []
    assert len(issues) == 1
    assert issues[0].code == "invalid_guidance_chunks"


def test_legacy_branch_does_not_apply_new_schema_validation(tmp_path) -> None:
    source = {
        "document_id": "",
        "title": "기존 문서",
        "institution": "공식기관",
        "source_url": "https://www.fsc.go.kr/test-fixture/legacy",
        "verified_at": "",
        "content": ["기존 문단"],
    }
    (tmp_path / "legacy.json").write_text(
        json.dumps(source, ensure_ascii=False), encoding="utf-8"
    )

    chunks, issues = load_knowledge_catalog(tmp_path)

    assert len(chunks) == 1
    assert issues == []


def test_exports_allowed_guidance_topics() -> None:
    assert "transfer_stop" in ALLOWED_GUIDANCE_TOPICS
    assert "general_stop" in ALLOWED_GUIDANCE_TOPICS


def test_core_guidance_topics_have_required_coverage() -> None:
    stats = validate_knowledge_catalog(
        KNOWLEDGE_DIR,
        min_documents=21,
        min_chunks=49,
    )

    assert stats.chunks_by_topic["transfer_stop"] >= 5
    assert stats.chunks_by_topic["card_payment"] >= 4
    assert stats.chunks_by_topic["identity_exposure"] >= 6
    assert stats.chunks_by_topic["credential_exposure"] >= 2
    assert stats.chunks_by_topic["malicious_app"] >= 5
    assert stats.chunks_by_topic["smishing_quishing"] >= 6
    assert stats.chunks_by_topic["general_stop"] >= 1


def test_official_guidance_catalog_meets_final_scope() -> None:
    stats = validate_knowledge_catalog(
        KNOWLEDGE_DIR,
        min_documents=30,
        min_chunks=69,
    )

    for topic in {
        "transfer_stop",
        "card_payment",
        "credential_exposure",
        "identity_exposure",
        "malicious_app",
        "smishing_quishing",
        "impersonation_verification",
        "online_trade",
        "loan_fee",
        "investment_crypto",
        "cash_voucher",
        "police_evidence",
        "general_stop",
    }:
        assert stats.chunks_by_topic[topic] >= 1


def test_specialized_guidance_uses_exact_appendix_a_slots() -> None:
    expected = {
        "ecrm_process.json": {
            "document_id": "ecrm_process",
            "source_url": "https://ecrm.police.go.kr/minwon/crs/quick/process",
            "chunks": {
                "report_sequence": "police_evidence",
                "representative_report_limit": "police_evidence",
            },
        },
        "ecrm_qna.json": {
            "document_id": "ecrm_qna",
            "source_url": "https://ecrm.police.go.kr/minwon/crs/quick/qna",
            "chunks": {
                "direct_trade_evidence": "police_evidence",
                "account_chat_evidence": "police_evidence",
                "recovery_options": "police_evidence",
            },
        },
        "ecrm_victim_relief.json": {
            "document_id": "ecrm_victim_relief",
            "source_url": "https://ecrm.police.go.kr/minwon/crs/quick/vichelp",
            "chunks": {
                "compensation_order": "police_evidence",
                "civil_recovery": "police_evidence",
            },
        },
        "kca_used_trade.json": {
            "document_id": "kca_used_trade",
            "source_url": "https://www.kca.go.kr/smartconsumer/sub.do?menukey=7101&mode=view&no=1003195530",
            "chunks": {
                "safe_payment": "online_trade",
                "victim_evidence": "online_trade",
            },
        },
        "consumer24_used_trade.json": {
            "document_id": "consumer24_used_trade",
            "source_url": "https://www.consumer.go.kr/user/ftc/consumer/cnsmrBBS/740/selectInfoCDMGCSLCDetail.do?cntntsId=00000347&infoId=A1078576",
            "chunks": {"trade_platform_dispute": "online_trade"},
        },
        "fsc_new_scam_2026.json": {
            "document_id": "fsc_new_scam_2026",
            "source_url": "https://www.fsc.go.kr/po010105/86544",
            "chunks": {
                "new_scam_bank_report": "transfer_stop",
                "investment_scam_hold": "investment_crypto",
                "new_scam_account_check": "general_stop",
            },
        },
        "fsc_new_scam_tf_2026.json": {
            "document_id": "fsc_new_scam_tf_2026",
            "source_url": "https://www.fsc.go.kr/po010101/86991",
            "chunks": {
                "scam_account_temporary_hold": "transfer_stop",
                "investment_romance_warning": "investment_crypto",
            },
        },
        "fsc_loan_voice_webtoon.json": {
            "document_id": "fsc_loan_voice_webtoon",
            "source_url": "https://www.fsc.go.kr/no040104?cnId=590",
            "chunks": {
                "loan_advance_fee": "loan_fee",
                "loan_transfer_stop": "transfer_stop",
            },
        },
        "police_voice_reconstruction.json": {
            "document_id": "police_voice_reconstruction",
            "source_url": "https://www.police.go.kr/user/bbs/BD_selectBbs.do?q_bbsCode=1002&q_bbscttSn=1B000001120299000",
            "chunks": {
                "institution_verify": "impersonation_verification",
                "loan_repayment_scam": "loan_fee",
                "cash_delivery_warning": "cash_voucher",
            },
        },
    }

    for filename, source_expectation in expected.items():
        source = json.loads((KNOWLEDGE_DIR / filename).read_text(encoding="utf-8"))
        assert source["document_id"] == source_expectation["document_id"]
        assert source["source_url"] == source_expectation["source_url"]
        assert {
            chunk["chunk_id"]: chunk["action_topics"]
            for chunk in source["guidance_chunks"]
        } == {
            chunk_id: [topic]
            for chunk_id, topic in source_expectation["chunks"].items()
        }


def test_consumer24_used_trade_metadata_matches_source() -> None:
    source = json.loads(
        (KNOWLEDGE_DIR / "consumer24_used_trade.json").read_text(encoding="utf-8")
    )
    chunk = source["guidance_chunks"][0]

    assert source["institution"] == "한국소비자원"
    assert source["title"] == "온라인 플랫폼에서 중고거래·리셀테크하는 Z세대"
    assert source["published_at"] == "2021-07-28"
    assert "사기와 환불" in chunk["content"]
    assert "상품 상태가 불량" in chunk["content"]
    assert "거래내역과 증빙서류" in chunk["content"]
    assert "플랫폼 내 신고·분쟁 접수 절차" not in chunk["content"]


def test_integrated_1394_contact_is_limited_to_supported_police_source() -> None:
    legacy_fsc_sources = (
        "fsc_smishing_response_2021.json",
        "fsc_voicephishing_one_stop_2023.json",
        "fsc_smishing_security_2025.json",
    )

    for filename in legacy_fsc_sources:
        source = json.loads((KNOWLEDGE_DIR / filename).read_text(encoding="utf-8"))
        assert all(chunk.get("contact") != "1394" for chunk in source["guidance_chunks"])

    police_source = json.loads(
        (KNOWLEDGE_DIR / "police_integrated_1394.json").read_text(encoding="utf-8")
    )
    assert any(
        chunk.get("contact") == "1394" for chunk in police_source["guidance_chunks"]
    )


def test_validation_rejects_duplicate_document_ids(tmp_path) -> None:
    for name in ("first", "second"):
        source = {
            "document_id": "duplicate",
            "title": name,
            "institution": "공식기관",
            "source_url": f"https://www.fsc.go.kr/test-fixture/{name}",
            "verified_at": "2026-08-09",
            "guidance_chunks": [
                {
                    "chunk_id": "step",
                    "action_topics": ["general_stop"],
                    "situations": ["suspicious"],
                    "trigger_features": ["의심 연락"],
                    "summary": "추가 행동 중단",
                    "content": "공식 채널에서 확인한다.",
                    "steps": ["추가 입력을 중단한다."],
                }
            ],
        }
        (tmp_path / f"{name}.json").write_text(
            json.dumps(source, ensure_ascii=False), encoding="utf-8"
        )

    with pytest.raises(CatalogValidationError, match="duplicate_document_id"):
        validate_knowledge_catalog(tmp_path, min_documents=1, min_chunks=1)


def test_validation_rejects_unknown_topics_and_insecure_urls(tmp_path) -> None:
    source = {
        "document_id": "invalid",
        "title": "잘못된 문서",
        "institution": "공식기관",
        "source_url": "http://official.example/invalid",
        "verified_at": "2026/08/09",
        "guidance_chunks": [
            {
                "chunk_id": "invalid",
                "action_topics": ["unknown_topic"],
                "situations": ["unknown"],
                "trigger_features": ["잘못된 특징"],
                "summary": "잘못된 주제를 가진 안내",
                "content": "검증에서 거부되어야 하는 안내",
                "steps": ["검증에서 거부한다."],
            }
        ],
    }
    (tmp_path / "invalid.json").write_text(
        json.dumps(source, ensure_ascii=False), encoding="utf-8"
    )

    with pytest.raises(CatalogValidationError) as error:
        validate_knowledge_catalog(tmp_path, min_documents=1, min_chunks=1)

    message = str(error.value)
    assert "invalid_source_url" in message
    assert "invalid_verified_at" in message
    assert "unknown_topic" in message


@pytest.mark.parametrize(
    "source_url",
    (
        "http://www.fsc.go.kr/unsafe",
        "https://user:password@www.fsc.go.kr/credentialed",
        "https://fsc.go.kr.evil.example/deceptive",
        "https://unreviewed.example/unknown",
    ),
)
def test_validation_rejects_non_official_or_deceptive_source_hosts(
    tmp_path,
    source_url: str,
) -> None:
    source = {
        "document_id": "invalid_source",
        "title": "검증되지 않은 출처",
        "institution": "공식기관",
        "source_url": source_url,
        "verified_at": "2026-08-09",
        "guidance_chunks": [
            {
                "chunk_id": "invalid_source",
                "action_topics": ["general_stop"],
                "situations": ["suspicious"],
                "trigger_features": ["의심 연락"],
                "summary": "검증되지 않은 출처를 거부한다.",
                "content": "정확한 공식기관 호스트만 허용한다.",
                "steps": ["공식 출처를 다시 확인한다."],
            }
        ],
    }
    (tmp_path / "invalid_source.json").write_text(
        json.dumps(source, ensure_ascii=False), encoding="utf-8"
    )

    with pytest.raises(CatalogValidationError, match="invalid_source_url"):
        validate_knowledge_catalog(tmp_path, min_documents=1, min_chunks=1)


def test_runtime_loader_excludes_invalid_new_schema_chunks(tmp_path) -> None:
    source = {
        "document_id": "invalid_runtime",
        "title": "잘못된 문서",
        "institution": "공식기관",
        "source_url": "https://www.fsc.go.kr/test-fixture/invalid-runtime",
        "verified_at": "2026-08-09",
        "guidance_chunks": [
            {
                "chunk_id": "invalid",
                "action_topics": ["unknown_topic"],
                "situations": ["suspicious"],
                "trigger_features": ["잘못된 특징"],
                "summary": "새 형식이지만 허용되지 않은 주제",
                "content": "런타임 인덱스에서 제외되어야 한다.",
                "steps": ["제외한다."],
            }
        ],
    }
    (tmp_path / "invalid_runtime.json").write_text(
        json.dumps(source, ensure_ascii=False), encoding="utf-8"
    )

    chunks, issues = load_knowledge_catalog(tmp_path)

    assert chunks == []
    assert "unknown_topic" in {issue.code for issue in issues}


@pytest.mark.parametrize(
    "field",
    ("action_topics", "situations", "trigger_features", "steps"),
)
def test_runtime_loader_rejects_whitespace_required_list_items(tmp_path, field) -> None:
    source = {
        "document_id": "blank_list_item",
        "title": "빈 목록 항목",
        "institution": "공식기관",
        "source_url": "https://www.fsc.go.kr/test-fixture/blank-list-item",
        "verified_at": "2026-08-09",
        "guidance_chunks": [
            {
                "chunk_id": "invalid",
                "action_topics": ["general_stop"],
                "situations": ["suspicious"],
                "trigger_features": ["의심 연락"],
                "summary": "빈 목록 항목이 있는 안내",
                "content": "빈 목록 항목은 제외되어야 한다.",
                "steps": ["공식 채널에서 확인한다."],
            }
        ],
    }
    source["guidance_chunks"][0][field] = [
        source["guidance_chunks"][0][field][0],
        "   ",
    ]
    (tmp_path / "blank_list_item.json").write_text(
        json.dumps(source, ensure_ascii=False), encoding="utf-8"
    )

    chunks, issues = load_knowledge_catalog(tmp_path)

    assert chunks == []
    assert "invalid_chunk_fields" in {issue.code for issue in issues}


@pytest.mark.parametrize("field", ("document_id", "title", "institution", "source_url", "verified_at"))
def test_runtime_loader_rejects_non_string_required_document_fields(tmp_path, field) -> None:
    source = {
        "document_id": "strict_document",
        "title": "엄격 검증 문서",
        "institution": "공식기관",
        "source_url": "https://www.fsc.go.kr/test-fixture/strict-document",
        "verified_at": "2026-08-09",
        "guidance_chunks": [],
    }
    source[field] = 123 if field != "title" else {"not": "text"}
    (tmp_path / "non_string_document.json").write_text(
        json.dumps(source, ensure_ascii=False), encoding="utf-8"
    )

    chunks, issues = load_knowledge_catalog(tmp_path)

    assert chunks == []
    assert "invalid_document_fields" in {issue.code for issue in issues}


@pytest.mark.parametrize("field", ("chunk_id", "summary", "content"))
def test_runtime_loader_rejects_non_string_required_chunk_fields(tmp_path, field) -> None:
    source = {
        "document_id": "strict_chunk",
        "title": "엄격 검증 청크",
        "institution": "공식기관",
        "source_url": "https://www.fsc.go.kr/test-fixture/strict-chunk",
        "verified_at": "2026-08-09",
        "guidance_chunks": [
            {
                "chunk_id": "valid_chunk",
                "action_topics": ["general_stop"],
                "situations": ["suspicious"],
                "trigger_features": ["의심 연락"],
                "summary": "유효한 요약",
                "content": "공식 채널에서 확인한다.",
                "steps": ["추가 입력을 중단한다."],
            }
        ],
    }
    source["guidance_chunks"][0][field] = 123 if field != "summary" else {"not": "text"}
    (tmp_path / "non_string_chunk.json").write_text(
        json.dumps(source, ensure_ascii=False), encoding="utf-8"
    )

    chunks, issues = load_knowledge_catalog(tmp_path)

    assert chunks == []
    assert "invalid_chunk_fields" in {issue.code for issue in issues}


@pytest.mark.parametrize("field", ("verified_at", "published_at"))
@pytest.mark.parametrize("value", ("20260809", "2026-8-09", "2026-02-30"))
def test_runtime_loader_rejects_non_strict_dates(tmp_path, field, value) -> None:
    source = {
        "document_id": "strict_date",
        "title": "엄격 날짜 문서",
        "institution": "공식기관",
        "source_url": "https://www.fsc.go.kr/test-fixture/strict-date",
        "published_at": "2026-01-01",
        "verified_at": "2026-08-09",
        "guidance_chunks": [],
    }
    source[field] = value
    (tmp_path / "invalid_date.json").write_text(
        json.dumps(source, ensure_ascii=False), encoding="utf-8"
    )

    chunks, issues = load_knowledge_catalog(tmp_path)

    assert chunks == []
    assert f"invalid_{field}" in {issue.code for issue in issues}


@pytest.mark.parametrize("value", (None, 0, {"year": 2026}))
def test_runtime_loader_rejects_non_string_published_at(tmp_path, value) -> None:
    source = {
        "document_id": "non_string_published",
        "title": "게시일 타입 문서",
        "institution": "공식기관",
        "source_url": "https://www.fsc.go.kr/test-fixture/non-string-published",
        "published_at": value,
        "verified_at": "2026-08-09",
        "guidance_chunks": [],
    }
    (tmp_path / "non_string_published.json").write_text(
        json.dumps(source, ensure_ascii=False), encoding="utf-8"
    )

    chunks, issues = load_knowledge_catalog(tmp_path)

    assert chunks == []
    assert "invalid_published_at" in {issue.code for issue in issues}
