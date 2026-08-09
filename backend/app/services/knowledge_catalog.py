from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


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


def _as_text(value: Any) -> str:
    return str(value).strip()


def _as_string_tuple(value: Any) -> tuple[str, ...]:
    if not isinstance(value, list):
        return ()
    return tuple(item for item in (_as_text(item) for item in value) if item)


def _issue(path: Path, code: str, message: str) -> CatalogIssue:
    return CatalogIssue(str(path), code, message)


def _load_atomic_document(
    path: Path,
    source: dict[str, Any],
    atomic_chunks: list[Any],
) -> tuple[list[KnowledgeChunk], list[CatalogIssue]]:
    chunks: list[KnowledgeChunk] = []
    issues: list[CatalogIssue] = []

    document_required = ("document_id", "title", "institution", "source_url", "verified_at")
    missing_document = [key for key in document_required if not _as_text(source.get(key, ""))]
    if missing_document:
        issues.append(_issue(path, "missing_document_fields", ",".join(missing_document)))
        return chunks, issues

    document_id = _as_text(source.get("document_id", ""))
    title = _as_text(source.get("title", ""))
    institution = _as_text(source.get("institution", ""))
    source_url = _as_text(source.get("source_url", ""))
    published_at = _as_text(source.get("published_at", ""))
    verified_at = _as_text(source.get("verified_at", ""))
    include_in_similar_cases = bool(source.get("include_in_similar_cases", False))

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
        missing_chunk = [key for key in chunk_required if not item.get(key)]
        if missing_chunk:
            issues.append(_issue(path, "missing_chunk_fields", ",".join(missing_chunk)))
            continue

        local_chunk_id = _as_text(item.get("chunk_id", ""))
        action_topics = _as_string_tuple(item.get("action_topics"))
        situations = _as_string_tuple(item.get("situations"))
        trigger_features = _as_string_tuple(item.get("trigger_features"))
        steps = _as_string_tuple(item.get("steps"))
        summary = _as_text(item.get("summary", ""))
        content = _as_text(item.get("content", ""))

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
                contact=_as_text(item.get("contact", "")),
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
