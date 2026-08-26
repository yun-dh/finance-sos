from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit


ALLOWED_GUIDANCE_TOPICS = frozenset(
    {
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
    }
)
ALLOWED_SITUATIONS = frozenset({"suspicious", "victimized"})
STRICT_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ALLOWED_OFFICIAL_SOURCE_HOSTS = frozenset(
    {
        "www.fsc.go.kr",
        "fsc.go.kr",
        "www.police.go.kr",
        "police.go.kr",
        "ecrm.police.go.kr",
        "www.kisa.or.kr",
        "kisa.or.kr",
        "www.kca.go.kr",
        "kca.go.kr",
        "www.consumer.go.kr",
        "consumer.go.kr",
        "msafer.or.kr",
        "www.msafer.or.kr",
        "kidc.eprivacy.go.kr",
        "eprivacy.go.kr",
        "www.eprivacy.go.kr",
        "payinfo.or.kr",
        "www.payinfo.or.kr",
        "gongsi.crefia.or.kr",
        "customer.crefia.or.kr",
        "rrncc.go.kr",
        "www.rrncc.go.kr",
    }
)


@dataclass(frozen=True)
class CatalogIssue:
    path: str
    code: str
    message: str


@dataclass(frozen=True)
class KnowledgeChunk:
    document_id: str
    chunk_id: str
    title: str
    content: str
    summary: str
    source_url: str
    institution: str
    published_at: str
    verified_at: str
    action_topics: tuple[str, ...]
    situations: tuple[str, ...]
    trigger_features: tuple[str, ...]
    steps: tuple[str, ...]
    contact: str
    include_in_similar_cases: bool


@dataclass(frozen=True)
class CatalogStats:
    document_count: int
    chunk_count: int
    chunks_by_topic: dict[str, int]


class CatalogValidationError(ValueError):
    def __init__(self, issues: list[CatalogIssue]) -> None:
        self.issues = issues
        super().__init__("; ".join(f"{issue.code}: {issue.message}" for issue in issues))


def _as_text(value: Any) -> str:
    return str(value).strip()


def _strict_text(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    cleaned = value.strip()
    return cleaned or None


def _optional_text(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def _as_string_tuple(value: Any) -> tuple[str, ...]:
    if not isinstance(value, list):
        return ()
    if any(not isinstance(item, str) or not item.strip() for item in value):
        return ()
    return tuple(item.strip() for item in value)


def _issue(path: Path, code: str, message: str) -> CatalogIssue:
    return CatalogIssue(str(path), code, message)


def _is_allowed_source_url(value: str) -> bool:
    try:
        parsed = urlsplit(value)
        port = parsed.port
    except ValueError:
        return False
    return (
        parsed.scheme == "https"
        and parsed.hostname in ALLOWED_OFFICIAL_SOURCE_HOSTS
        and parsed.username is None
        and parsed.password is None
        and port in {None, 443}
    )


def _is_iso_date(value: Any) -> bool:
    if not isinstance(value, str) or not STRICT_DATE_PATTERN.fullmatch(value):
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def _load_atomic_document(
    path: Path,
    source: dict[str, Any],
    atomic_chunks: list[Any],
) -> tuple[list[KnowledgeChunk], list[CatalogIssue]]:
    chunks: list[KnowledgeChunk] = []
    issues: list[CatalogIssue] = []

    document_required = ("document_id", "title", "institution", "source_url", "verified_at")
    invalid_document = [
        key for key in document_required if key in source and not isinstance(source[key], str)
    ]
    missing_document = [
        key for key in document_required
        if key not in source or (isinstance(source[key], str) and not source[key].strip())
    ]
    if invalid_document:
        issues.append(_issue(path, "invalid_document_fields", ",".join(invalid_document)))
    if missing_document:
        issues.append(_issue(path, "missing_document_fields", ",".join(missing_document)))
    if invalid_document or missing_document:
        return chunks, issues

    document_id = _strict_text(source["document_id"])
    title = _strict_text(source["title"])
    institution = _strict_text(source["institution"])
    source_url = _strict_text(source["source_url"])
    published_at_raw = source.get("published_at", "")
    published_at = _optional_text(published_at_raw)
    verified_at = _strict_text(source["verified_at"])
    assert document_id is not None
    assert title is not None
    assert institution is not None
    assert source_url is not None
    assert verified_at is not None
    include_in_similar_cases = bool(source.get("include_in_similar_cases", False))

    if not _is_allowed_source_url(source_url):
        issues.append(_issue(path, "invalid_source_url", source_url))
        return chunks, issues
    if not _is_iso_date(verified_at):
        issues.append(_issue(path, "invalid_verified_at", verified_at))
        return chunks, issues
    if published_at_raw != "" and not _is_iso_date(published_at_raw):
        issues.append(_issue(path, "invalid_published_at", str(published_at_raw)))
        return chunks, issues

    for index, item in enumerate(atomic_chunks):
        if not isinstance(item, dict):
            issues.append(_issue(path, "invalid_chunk_entry", f"index={index}"))
            continue

        chunk_required = (
            "chunk_id",
            "action_topics",
            "situations",
            "trigger_features",
            "summary",
            "content",
            "steps",
        )
        invalid_chunk = [
            key
            for key in ("chunk_id", "summary", "content")
            if key in item and not isinstance(item[key], str)
        ]
        missing_chunk = [
            key for key in chunk_required
            if key not in item
            or not item[key]
            or (isinstance(item[key], str) and not item[key].strip())
        ]
        if invalid_chunk:
            issues.append(_issue(path, "invalid_chunk_fields", f"index={index}"))
            continue
        if missing_chunk:
            issues.append(_issue(path, "missing_chunk_fields", ",".join(missing_chunk)))
            continue

        local_chunk_id = _strict_text(item["chunk_id"])
        action_topics = _as_string_tuple(item.get("action_topics"))
        situations = _as_string_tuple(item.get("situations"))
        trigger_features = _as_string_tuple(item.get("trigger_features"))
        steps = _as_string_tuple(item.get("steps"))
        summary = _strict_text(item["summary"])
        content = _strict_text(item["content"])

        if (
            not local_chunk_id
            or not action_topics
            or not situations
            or not trigger_features
            or not steps
            or not summary
            or not content
        ):
            issues.append(_issue(path, "invalid_chunk_fields", f"index={index}"))
            continue

        unknown_topics = [topic for topic in action_topics if topic not in ALLOWED_GUIDANCE_TOPICS]
        if unknown_topics:
            issues.append(_issue(path, "unknown_topic", ",".join(unknown_topics)))
            continue

        unknown_situations = [
            situation for situation in situations if situation not in ALLOWED_SITUATIONS
        ]
        if unknown_situations:
            issues.append(_issue(path, "unknown_situation", ",".join(unknown_situations)))
            continue

        chunks.append(
            KnowledgeChunk(
                document_id=document_id,
                chunk_id=f"{document_id}:{local_chunk_id}",
                title=title,
                content=content,
                summary=summary,
                source_url=source_url,
                institution=institution,
                published_at=published_at,
                verified_at=verified_at,
                action_topics=action_topics,
                situations=situations,
                trigger_features=trigger_features,
                steps=steps,
                contact=_optional_text(item.get("contact", "")),
                include_in_similar_cases=include_in_similar_cases,
            )
        )

    return chunks, issues


def _load_legacy_document(path: Path, source: dict[str, Any]) -> list[KnowledgeChunk]:
    content = source.get("content", [])
    paragraphs = content if isinstance(content, list) else str(content).split("\n\n")
    chunks: list[KnowledgeChunk] = []

    for index, paragraph in enumerate(paragraphs):
        cleaned = _as_text(paragraph)
        if not cleaned:
            continue
        chunks.append(
            KnowledgeChunk(
                document_id=path.stem,
                chunk_id=f"{path.stem}-{index}",
                title=_as_text(source.get("title", path.stem)),
                content=cleaned,
                summary=_as_text(source.get("case_summary", "")),
                source_url=_as_text(source.get("source_url", "")),
                institution=_as_text(source.get("institution", "")),
                published_at=_as_text(source.get("published_at", "")),
                verified_at="",
                action_topics=(),
                situations=(),
                trigger_features=(),
                steps=(),
                contact="",
                include_in_similar_cases=bool(source.get("include_in_similar_cases", True)),
            )
        )

    return chunks


def load_knowledge_catalog(
    knowledge_dir: str | Path,
) -> tuple[list[KnowledgeChunk], list[CatalogIssue]]:
    chunks: list[KnowledgeChunk] = []
    issues: list[CatalogIssue] = []

    for path in sorted(Path(knowledge_dir).glob("*.json")):
        try:
            source = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            issues.append(_issue(path, "invalid_json", str(error)))
            continue

        if not isinstance(source, dict):
            issues.append(_issue(path, "invalid_document_root", type(source).__name__))
            continue

        if "guidance_chunks" in source:
            atomic_chunks = source.get("guidance_chunks")
            if not isinstance(atomic_chunks, list):
                issues.append(
                    _issue(path, "invalid_guidance_chunks", type(atomic_chunks).__name__)
                )
                continue
            loaded_chunks, loaded_issues = _load_atomic_document(path, source, atomic_chunks)
            chunks.extend(loaded_chunks)
            issues.extend(loaded_issues)
            continue

        chunks.extend(_load_legacy_document(path, source))

    return chunks, issues


def validate_knowledge_catalog(
    knowledge_dir: str | Path,
    *,
    min_documents: int = 25,
    min_chunks: int = 50,
) -> CatalogStats:
    base = Path(knowledge_dir)
    chunks, issues = load_knowledge_catalog(base)
    document_paths: dict[str, str] = {}
    source_paths: dict[str, str] = {}

    for path in sorted(base.glob("*.json")):
        try:
            source = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue

        if not isinstance(source, dict):
            continue

        if "guidance_chunks" not in source:
            issues.append(CatalogIssue(str(path), "legacy_schema", "guidance_chunks required"))
            continue

        guidance_chunks = source.get("guidance_chunks")
        if not isinstance(guidance_chunks, list):
            continue

        document_id = _strict_text(source.get("document_id")) or ""
        source_url = _strict_text(source.get("source_url")) or ""

        if document_id and document_id in document_paths:
            issues.append(CatalogIssue(str(path), "duplicate_document_id", document_id))
        if document_id:
            document_paths[document_id] = str(path)

        if source_url and source_url in source_paths:
            issues.append(CatalogIssue(str(path), "duplicate_source_url", source_url))
        if source_url:
            source_paths[source_url] = str(path)

        if not _is_allowed_source_url(source_url):
            issues.append(CatalogIssue(str(path), "invalid_source_url", source_url))

        verified_at = source.get("verified_at")
        if not _is_iso_date(verified_at):
            issues.append(CatalogIssue(str(path), "invalid_verified_at", verified_at))
        published_at = source.get("published_at", "")
        if published_at != "" and not _is_iso_date(published_at):
            issues.append(CatalogIssue(str(path), "invalid_published_at", str(published_at)))

        for item in guidance_chunks:
            if not isinstance(item, dict):
                continue
            for topic in _as_string_tuple(item.get("action_topics")):
                if topic not in ALLOWED_GUIDANCE_TOPICS:
                    issues.append(CatalogIssue(str(path), "unknown_topic", topic))
            for situation in _as_string_tuple(item.get("situations")):
                if situation not in ALLOWED_SITUATIONS:
                    issues.append(CatalogIssue(str(path), "unknown_situation", situation))

    seen_chunk_ids: set[str] = set()
    chunks_by_topic = {topic: 0 for topic in ALLOWED_GUIDANCE_TOPICS}
    for chunk in chunks:
        if chunk.chunk_id in seen_chunk_ids:
            issues.append(CatalogIssue(chunk.chunk_id, "duplicate_chunk_id", chunk.chunk_id))
        seen_chunk_ids.add(chunk.chunk_id)

        for topic in chunk.action_topics:
            if topic not in ALLOWED_GUIDANCE_TOPICS:
                issues.append(CatalogIssue(chunk.chunk_id, "unknown_topic", topic))
            else:
                chunks_by_topic[topic] += 1

        for situation in chunk.situations:
            if situation not in ALLOWED_SITUATIONS:
                issues.append(CatalogIssue(chunk.chunk_id, "unknown_situation", situation))

    if len(document_paths) < min_documents:
        issues.append(CatalogIssue(str(base), "insufficient_documents", str(len(document_paths))))
    if len(chunks) < min_chunks:
        issues.append(CatalogIssue(str(base), "insufficient_chunks", str(len(chunks))))

    if issues:
        raise CatalogValidationError(issues)

    return CatalogStats(
        document_count=len(document_paths),
        chunk_count=len(chunks),
        chunks_by_topic=chunks_by_topic,
    )
