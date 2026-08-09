import json

from app.services.knowledge_catalog import ALLOWED_GUIDANCE_TOPICS, load_knowledge_catalog


def test_loads_atomic_guidance_chunks(tmp_path) -> None:
    source = {
        "document_id": "official_transfer",
        "title": "송금 피해 대응",
        "institution": "공식기관",
        "source_url": "https://official.example/transfer",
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
        "source_url": "https://official.example/legacy",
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
        "source_url": "https://official.example/transfer",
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
        "source_url": "https://official.example/transfer",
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
        "source_url": "https://official.example/legacy",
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
