# Official Guidance Knowledge Expansion Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Expand Finance SOS from five general guidance documents to at least 25 verified official sources and 50 atomic guidance chunks, then improve response-source matching with topic filtering plus local TF-IDF ranking.

**Architecture:** Keep `CaseRetriever` unchanged for similar scam cases. Add a focused catalog loader/validator for official guidance JSON, derive deterministic guidance topics from `AnalyzeRequest`, filter candidate chunks by situation and topic, and rank candidates with 75% character n-gram TF-IDF plus 25% topic overlap. Preserve rule-based risk and action priority, legacy JSON readability, local execution, and safe fallback when no matching source exists.

**Tech Stack:** Python 3.13, FastAPI, Pydantic, scikit-learn TF-IDF/cosine similarity, pytest, Next.js 16, React, TypeScript.

## Global Constraints

- Official guidance sources only: government, public agencies, ECRM, KISA/Boho, Msafer, Payinfo, and public industry associations.
- Store paraphrased action guidance; do not copy long sections of source pages.
- Final catalog minimum: 25 unique official source URLs and 50 atomic guidance chunks.
- Controlled topic list: `transfer_stop`, `card_payment`, `credential_exposure`, `identity_exposure`, `malicious_app`, `smishing_quishing`, `impersonation_verification`, `online_trade`, `loan_fee`, `investment_crypto`, `cash_voucher`, `police_evidence`, `general_stop`.
- Current official contact roles as verified on 2026-08-09: integrated phishing report/consultation `1394`, emergency police `112`, Financial Supervisory Service `1332`, KISA `118`.
- Do not add embeddings, a vector database, an LLM, live web search, or automatic crawling.
- Original screenshots remain memory-only; only masked OCR and masked additional-info text may enter retrieval queries.
- `KnowledgeRetriever` supplies official evidence but never changes risk level or action priority.
- Preserve unrelated untracked files and do not stage the HWPX attachment or the older untracked case-retrieval plan.

---

## Planned File Structure

```text
backend/app/services/knowledge_catalog.py
  # Controlled topics, atomic guidance data classes, JSON loading, validation.

backend/app/services/retrieval.py
  # guidance_topics_for() and topic-filtered KnowledgeRetriever ranking.

backend/app/services/analysis.py
  # Action-specific topic routing and current contact copy.

backend/scripts/validate_knowledge_catalog.py
  # CI/local command that fails on invalid catalog data.

backend/data/knowledge/*.json
  # One file per unique official source; one or more guidance_chunks per file.

backend/tests/test_knowledge_catalog.py
  # New/legacy schema, validation, duplicate and malformed data tests.

backend/tests/test_retrieval.py
  # Topic extraction, candidate filtering, score ordering, fallback tests.

backend/tests/test_guidance_evaluation.py
  # Aggregate Top-1, Top-3, and safety-mismatch quality gates.

backend/tests/fixtures/guidance_retrieval_cases.json
  # At least 30 representative user situations and expected results.

backend/tests/test_analysis_api.py
  # Action-specific official source and 1394 contact contract tests.

frontend/app/page.tsx
  # Current 1394 urgent CTA and existing action/source presentation.

README.md, backend/README.md, docs/TEAM_HANDOFF.md
  # Catalog format, update workflow, validation and limitations.
```

---

### Task 0: Checkpoint the Existing Concrete-Action Work

**Files:**
- Stage only: `README.md`
- Stage only: `backend/app/schemas.py`
- Stage only: `backend/app/services/analysis.py`
- Stage only: `backend/app/services/retrieval.py`
- Stage only: `backend/tests/test_analysis_api.py`
- Stage only: `backend/tests/test_retrieval.py`
- Stage only: `docs/TEAM_HANDOFF.md`
- Stage only: `frontend/app/page.tsx`
- Stage only: `frontend/lib/api.ts`

**Interfaces:**
- Consumes: the already-verified action `steps`, `contact`, and `sources` working-tree implementation.
- Produces: a clean baseline commit before catalog schema work begins.

- [ ] **Step 1: Re-run the existing backend baseline**

Run:

```bash
cd backend
python -m pytest -q
```

Expected: 29 tests pass. The existing Starlette/httpx deprecation warning is allowed and must be reported, not hidden.

- [ ] **Step 2: Re-run the existing frontend baseline**

Run:

```bash
cd frontend
npm run typecheck
npm run build
```

Expected: typecheck and production build exit with status 0. If Next.js rewrites `frontend/next-env.d.ts`, restore only the generated import-path change before staging.

- [ ] **Step 3: Stage only the existing feature files**

```bash
git add README.md backend/app/schemas.py backend/app/services/analysis.py backend/app/services/retrieval.py backend/tests/test_analysis_api.py backend/tests/test_retrieval.py docs/TEAM_HANDOFF.md frontend/app/page.tsx frontend/lib/api.ts
git diff --cached --name-only
```

Expected: exactly the nine listed files. Do not stage the HWPX file or `docs/superpowers/plans/2026-08-08-case-level-similar-case-retrieval.md`.

- [ ] **Step 4: Commit the baseline**

```bash
git commit -m "feat: add official response guidance"
```

---

### Task 1: Add the Atomic Guidance Catalog Model and Compatible Loader

**Files:**
- Create: `backend/app/services/knowledge_catalog.py`
- Create: `backend/tests/test_knowledge_catalog.py`
- Modify: `backend/app/services/retrieval.py`

**Interfaces:**
- Consumes: `backend/data/knowledge/*.json` and the existing legacy `content` array format.
- Produces: `ALLOWED_GUIDANCE_TOPICS`, `KnowledgeChunk`, `CatalogIssue`, and `load_knowledge_catalog(knowledge_dir: str | Path) -> tuple[list[KnowledgeChunk], list[CatalogIssue]]`.

- [ ] **Step 1: Write failing tests for new and legacy document loading**

Add these tests to `backend/tests/test_knowledge_catalog.py`:

```python
import json

from app.services.knowledge_catalog import load_knowledge_catalog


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
```

- [ ] **Step 2: Run the tests and verify RED**

Run:

```bash
cd backend
python -m pytest tests/test_knowledge_catalog.py -q
```

Expected: collection fails because `app.services.knowledge_catalog` does not exist.

- [ ] **Step 3: Implement the minimal catalog types and loader**

Create `backend/app/services/knowledge_catalog.py` with these public types and signatures:

```python
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


ALLOWED_GUIDANCE_TOPICS = frozenset({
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
})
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


def load_knowledge_catalog(
    knowledge_dir: str | Path,
) -> tuple[list[KnowledgeChunk], list[CatalogIssue]]:
    chunks: list[KnowledgeChunk] = []
    issues: list[CatalogIssue] = []
    for path in sorted(Path(knowledge_dir).glob("*.json")):
        try:
            source = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            issues.append(CatalogIssue(str(path), "invalid_json", str(error)))
            continue

        atomic_chunks = source.get("guidance_chunks")
        if isinstance(atomic_chunks, list):
            document_id = str(source.get("document_id", "")).strip()
            document_required = ("document_id", "title", "institution", "source_url", "verified_at")
            missing_document = [key for key in document_required if not str(source.get(key, "")).strip()]
            if missing_document:
                issues.append(CatalogIssue(
                    str(path), "missing_document_fields", ",".join(missing_document)
                ))
                continue

            for item in atomic_chunks:
                chunk_required = (
                    "chunk_id", "action_topics", "situations", "trigger_features",
                    "summary", "content", "steps",
                )
                missing_chunk = [key for key in chunk_required if not item.get(key)]
                if missing_chunk:
                    issues.append(CatalogIssue(
                        str(path), "missing_chunk_fields", ",".join(missing_chunk)
                    ))
                    continue
                local_chunk_id = str(item["chunk_id"]).strip()
                chunks.append(KnowledgeChunk(
                    document_id=document_id,
                    chunk_id=f"{document_id}:{local_chunk_id}",
                    title=str(source["title"]).strip(),
                    content=str(item["content"]).strip(),
                    summary=str(item["summary"]).strip(),
                    source_url=str(source["source_url"]).strip(),
                    institution=str(source["institution"]).strip(),
                    published_at=str(source.get("published_at", "")).strip(),
                    verified_at=str(source["verified_at"]).strip(),
                    action_topics=tuple(str(value) for value in item["action_topics"]),
                    situations=tuple(str(value) for value in item["situations"]),
                    trigger_features=tuple(str(value) for value in item["trigger_features"]),
                    steps=tuple(str(value) for value in item["steps"]),
                    contact=str(item.get("contact", "")).strip(),
                    include_in_similar_cases=bool(source.get("include_in_similar_cases", False)),
                ))
            continue

        content = source.get("content", [])
        paragraphs = content if isinstance(content, list) else str(content).split("\n\n")
        for index, paragraph in enumerate(paragraphs):
            cleaned = str(paragraph).strip()
            if not cleaned:
                continue
            chunks.append(KnowledgeChunk(
                document_id=path.stem,
                chunk_id=f"{path.stem}-{index}",
                title=str(source.get("title", path.stem)).strip(),
                content=cleaned,
                summary=str(source.get("case_summary", "")).strip(),
                source_url=str(source.get("source_url", "")).strip(),
                institution=str(source.get("institution", "")).strip(),
                published_at=str(source.get("published_at", "")).strip(),
                verified_at="",
                action_topics=(),
                situations=(),
                trigger_features=(),
                steps=(),
                contact="",
                include_in_similar_cases=bool(source.get("include_in_similar_cases", True)),
            ))
    return chunks, issues
```

Implementation rules:

1. Iterate sorted `*.json` files.
2. A `guidance_chunks` document uses `<document_id>:<chunk_id>` as runtime `chunk_id`.
3. A legacy document uses `path.stem` as `document_id` and preserves the existing `<path.stem>-<paragraph-index>` `chunk_id` format.
4. Invalid JSON adds `CatalogIssue(code="invalid_json")` and skips that file.
5. Missing required new-schema fields add a specific issue and skip only the invalid chunk or document.
6. Legacy files remain readable without new-schema validation issues.

Remove the duplicate `KnowledgeChunk` definition from `retrieval.py` and import it from `knowledge_catalog.py`.

- [ ] **Step 4: Run the loader tests and existing retrieval tests**

```bash
cd backend
python -m pytest tests/test_knowledge_catalog.py tests/test_retrieval.py -q
```

Expected: all selected tests pass, including legacy KnowledgeRetriever behavior.

- [ ] **Step 5: Commit the catalog loader**

```bash
git add backend/app/services/knowledge_catalog.py backend/app/services/retrieval.py backend/tests/test_knowledge_catalog.py
git commit -m "feat: add atomic guidance catalog loader"
```

---

### Task 2: Add Strict Catalog Validation and a Validation Command

**Files:**
- Modify: `backend/app/services/knowledge_catalog.py`
- Modify: `backend/tests/test_knowledge_catalog.py`
- Create: `backend/scripts/validate_knowledge_catalog.py`

**Interfaces:**
- Consumes: `load_knowledge_catalog()` and the controlled topic/situation sets.
- Produces: `CatalogStats`, `CatalogValidationError`, and `validate_knowledge_catalog(knowledge_dir, min_documents=25, min_chunks=50) -> CatalogStats`.

- [ ] **Step 1: Write failing validation tests**

Append:

```python
import pytest

from app.services.knowledge_catalog import (
    CatalogValidationError,
    validate_knowledge_catalog,
)


def test_validation_rejects_duplicate_document_ids(tmp_path) -> None:
    for name in ("first", "second"):
        source = {
            "document_id": "duplicate",
            "title": name,
            "institution": "공식기관",
            "source_url": f"https://official.example/{name}",
            "verified_at": "2026-08-09",
            "guidance_chunks": [{
                "chunk_id": "step",
                "action_topics": ["general_stop"],
                "situations": ["suspicious"],
                "trigger_features": ["의심 연락"],
                "summary": "추가 행동 중단",
                "content": "공식 채널에서 확인한다.",
                "steps": ["추가 입력을 중단한다."],
            }],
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
        "guidance_chunks": [{
            "chunk_id": "invalid",
            "action_topics": ["unknown_topic"],
            "situations": ["unknown"],
            "trigger_features": ["잘못된 특징"],
            "summary": "잘못된 주제를 가진 안내",
            "content": "검증에서 거부되어야 하는 안내",
            "steps": ["검증에서 거부한다."],
        }],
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


def test_runtime_loader_excludes_invalid_new_schema_chunks(tmp_path) -> None:
    source = {
        "document_id": "invalid_runtime",
        "title": "잘못된 문서",
        "institution": "공식기관",
        "source_url": "https://official.example/invalid-runtime",
        "verified_at": "2026-08-09",
        "guidance_chunks": [{
            "chunk_id": "invalid",
            "action_topics": ["unknown_topic"],
            "situations": ["suspicious"],
            "trigger_features": ["잘못된 특징"],
            "summary": "새 형식이지만 허용되지 않은 주제",
            "content": "런타임 인덱스에서 제외되어야 한다.",
            "steps": ["제외한다."],
        }],
    }
    (tmp_path / "invalid_runtime.json").write_text(
        json.dumps(source, ensure_ascii=False), encoding="utf-8"
    )

    chunks, issues = load_knowledge_catalog(tmp_path)

    assert chunks == []
    assert "unknown_topic" in {issue.code for issue in issues}
```

- [ ] **Step 2: Run and verify RED**

```bash
cd backend
python -m pytest tests/test_knowledge_catalog.py -q
```

Expected: import failure for the validation interfaces.

- [ ] **Step 3: Implement runtime-safe parsing and strict validation**

First refactor the new-schema branch of `load_knowledge_catalog()` so document-level errors skip the whole document and chunk-level errors skip only that chunk. It must never raise because a JSON root or chunk is the wrong type. Record `CatalogIssue` codes for: non-object roots, non-list `guidance_chunks`, missing/blank string fields, missing/non-list/blank list items, non-HTTPS source URLs, invalid `verified_at`, unknown topics, and unknown situations. Do not apply these strict rules to the legacy `content` branch; preserving legacy readability is intentional. Never include invalid new-schema chunks in the returned runtime list.

Then add `from datetime import date` and the following strict validation interfaces. The validator reuses loader issues and adds cross-file uniqueness and minimum-count checks:

```python
@dataclass(frozen=True)
class CatalogStats:
    document_count: int
    chunk_count: int
    chunks_by_topic: dict[str, int]


class CatalogValidationError(ValueError):
    def __init__(self, issues: list[CatalogIssue]) -> None:
        self.issues = issues
        super().__init__("; ".join(f"{issue.code}: {issue.message}" for issue in issues))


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
            continue  # load_knowledge_catalog already recorded invalid_document
        if "guidance_chunks" not in source:
            issues.append(CatalogIssue(str(path), "legacy_schema", "guidance_chunks required"))
            continue
        if not isinstance(source.get("guidance_chunks"), list):
            # The runtime loader already recorded invalid_guidance_chunks.
            continue
        document_id = str(source.get("document_id", "")).strip()
        source_url = str(source.get("source_url", "")).strip()
        if document_id and document_id in document_paths:
            issues.append(CatalogIssue(str(path), "duplicate_document_id", document_id))
        if document_id:
            document_paths[document_id] = str(path)
        if source_url and source_url in source_paths:
            issues.append(CatalogIssue(str(path), "duplicate_source_url", source_url))
        if source_url:
            source_paths[source_url] = str(path)
        if not source_url.startswith("https://"):
            issues.append(CatalogIssue(str(path), "invalid_source_url", source_url))
        verified_at = str(source.get("verified_at", ""))
        try:
            date.fromisoformat(verified_at)
        except ValueError:
            issues.append(CatalogIssue(str(path), "invalid_verified_at", verified_at))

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
    return CatalogStats(len(document_paths), len(chunks), chunks_by_topic)
```

Validate unique `document_id`, unique runtime `chunk_id`, unique `source_url`, HTTPS URLs, `YYYY-MM-DD` verified dates, non-empty title/institution/summary/content/trigger features/steps, allowed topics, allowed situations, and minimum counts. Legacy documents may load at runtime but strict validation must report `legacy_schema` until migrated.

Create `backend/scripts/validate_knowledge_catalog.py` as a thin wrapper that calls the function against `backend/data/knowledge`, prints JSON stats on success, prints issues to stderr on failure, and exits 1 on failure.

- [ ] **Step 4: Verify GREEN**

```bash
cd backend
python -m pytest tests/test_knowledge_catalog.py -q
```

Expected: all catalog unit tests pass. Do not run the real catalog validator yet; the existing five files are intentionally not migrated until Tasks 5–6.

- [ ] **Step 5: Commit validation**

```bash
git add backend/app/services/knowledge_catalog.py backend/scripts/validate_knowledge_catalog.py backend/tests/test_knowledge_catalog.py
git commit -m "feat: validate official guidance catalog"
```

---

### Task 3: Derive Deterministic Guidance Topics from Intake Data

**Files:**
- Modify: `backend/app/services/retrieval.py`
- Modify: `backend/tests/test_retrieval.py`

**Interfaces:**
- Consumes: `AnalyzeRequest`, answer values, masked OCR/additional-info text, and `ALLOWED_GUIDANCE_TOPICS`.
- Produces: `guidance_topics_for(request: AnalyzeRequest) -> tuple[str, ...]`.

- [ ] **Step 1: Write failing topic-extraction tests**

```python
from app.services.retrieval import guidance_topics_for


def test_guidance_topics_cover_combined_victim_actions() -> None:
    topics = guidance_topics_for(AnalyzeRequest(
        situation="victimized",
        answers={
            "financial_loss": "transfer",
            "exposed_info": ["verification_code", "identity_document"],
            "app_action": ["remote_control"],
        },
    ))

    assert topics == (
        "transfer_stop",
        "credential_exposure",
        "identity_exposure",
        "malicious_app",
        "police_evidence",
    )


def test_guidance_topics_use_ocr_for_investment_and_voucher_signals() -> None:
    topics = guidance_topics_for(AnalyzeRequest(
        situation="suspicious",
        ocr_text="투자리딩방에서 원금 보장을 약속하며 상품권 핀번호를 요구했습니다.",
    ))

    assert "investment_crypto" in topics
    assert "cash_voucher" in topics


def test_guidance_topics_cover_multi_topic_requested_actions() -> None:
    topics = guidance_topics_for(AnalyzeRequest(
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
    ))

    assert topics == (
        "transfer_stop",
        "credential_exposure",
        "identity_exposure",
        "malicious_app",
        "smishing_quishing",
        "impersonation_verification",
    )


def test_guidance_topics_use_masked_additional_description() -> None:
    topics = guidance_topics_for(AnalyzeRequest(
        situation="victimized",
        additional_info={"description": "내 명의로 모르는 계좌와 휴대폰이 개통됐어요."},
    ))

    assert "identity_exposure" in topics
    assert "police_evidence" in topics


def test_guidance_topics_fall_back_to_general_stop() -> None:
    topics = guidance_topics_for(AnalyzeRequest(
        situation="suspicious",
        answers={},
    ))

    assert topics == ("general_stop",)
```

- [ ] **Step 2: Run and verify RED**

```bash
cd backend
python -m pytest tests/test_retrieval.py -q
```

Expected: import failure because `guidance_topics_for` is missing.

- [ ] **Step 3: Implement exact answer and OCR mappings**

Collect matching topics into a set, then return them in `ALLOWED_GUIDANCE_TOPICS` order so JSON key order cannot change ranking behavior. One answer may map to multiple topics. Implement these mappings:

```python
GUIDANCE_ANSWER_TOPICS = {
    ("financial_loss", "transfer"): ("transfer_stop",),
    ("financial_loss", "payment"): ("card_payment",),
    ("financial_loss", "cash_or_asset"): ("cash_voucher",),
    ("exposed_info", "card_details"): ("card_payment",),
    ("exposed_info", "credentials"): ("credential_exposure",),
    ("exposed_info", "verification_code"): ("credential_exposure",),
    ("exposed_info", "identity_document"): ("identity_exposure",),
    ("exposed_info", "account_number"): ("identity_exposure",),
    ("app_action", "installed"): ("malicious_app",),
    ("app_action", "permission_allowed"): ("malicious_app",),
    ("app_action", "remote_control"): ("malicious_app",),
    ("app_action", "security_app_deleted"): ("malicious_app",),
    ("digital_action", "link_clicked"): ("smishing_quishing",),
    ("digital_action", "qr_scanned"): ("smishing_quishing",),
    ("digital_action", "attachment_opened"): ("smishing_quishing",),
    ("digital_action", "app_downloaded"): ("smishing_quishing", "malicious_app"),
    ("requested_action", "transfer_or_withdrawal"): ("transfer_stop",),
    ("requested_action", "info_or_code"): ("credential_exposure", "identity_exposure"),
    ("requested_action", "app_or_remote"): ("malicious_app",),
    ("requested_action", "secrecy_or_isolation"): ("impersonation_verification",),
    ("requested_action", "loan_repayment"): ("loan_fee",),
    ("requested_action", "upfront_fee"): ("loan_fee",),
    ("trade_status", "payment_sent"): ("online_trade",),
    ("trade_status", "seller_off_platform"): ("online_trade",),
    ("trade_status", "delivery_missing"): ("online_trade",),
    ("trade_status", "seller_disappeared"): ("online_trade",),
}
```

Map institution/family/public-agency/loan-investment `caller_claim` values to `impersonation_verification`, and `trade_seller` to `online_trade`; map `device_status` compromise values to `malicious_app`. Build keyword input from masked `additional_info` values plus masked OCR text. OCR/free-text groups must include Korean terms for investment/리딩방/원금보장/가상자산/코인/손실복구, 상품권/핀번호/현금 전달, QR/링크/앱 설치/원격제어, 송금/이체, 카드/CVC, OTP/인증번호/비밀번호, 신분증/주민등록번호/명의도용/내 명의 휴대폰/휴대폰 개통/모르는 계좌/계좌 개설/대출 개설, 중고거래/미배송/판매자 연락두절, 대출/보증금/수수료/선입금. Map the phone-line and unknown-account identity terms in that list to `identity_exposure` so they can retrieve the Msafer and AccountInfo chunks.

Preserve prototype compatibility by mapping `answers["transfer"] == "네, 보냈어요"` to `transfer_stop` and `answers["personal_info"] == "네, 입력했어요"` to both `credential_exposure` and `identity_exposure`.

Append `police_evidence` for `situation="victimized"`. Return `general_stop` only when no specific topic exists.

- [ ] **Step 4: Verify GREEN and regression safety**

```bash
cd backend
python -m pytest tests/test_retrieval.py -q
```

Expected: all retrieval tests pass.

- [ ] **Step 5: Commit topic extraction**

```bash
git add backend/app/services/retrieval.py backend/tests/test_retrieval.py
git commit -m "feat: derive official guidance topics"
```

---

### Task 4: Filter Guidance Candidates and Combine Topic/TF-IDF Scores

**Files:**
- Modify: `backend/app/services/retrieval.py`
- Modify: `backend/tests/test_retrieval.py`

**Interfaces:**
- Consumes: atomic `KnowledgeChunk` metadata and `guidance_topics_for()` output.
- Produces: `KnowledgeRetriever.search(query, top_k=3, *, topics=(), situation=None) -> list[KnowledgeResult]` with backward-compatible unfiltered calls.

- [ ] **Step 1: Write failing behavior tests**

Use this fixture helper to write new-schema documents:

```python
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
        "guidance_chunks": [{
            "chunk_id": "guidance",
            "action_topics": [topic],
            "situations": situations,
            "trigger_features": content.split(),
            "summary": content,
            "content": content,
            "steps": [content],
        }],
    }
    (tmp_path / f"{document_id}.json").write_text(
        json.dumps(source, ensure_ascii=False), encoding="utf-8"
    )
```

Then add:

```python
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
    # Reuse the existing legacy smishing fixture.
    retriever = KnowledgeRetriever(tmp_path)
    results = retriever.search("스미싱 링크", top_k=1)

    assert results[0].similarity > 0
```

- [ ] **Step 2: Run and verify RED**

```bash
cd backend
python -m pytest tests/test_retrieval.py -q
```

Expected: `KnowledgeRetriever.search()` rejects the `topics` or `situation` keyword.

- [ ] **Step 3: Implement candidate filtering and ranking**

Extend `KnowledgeResult` with `document_id`, `action_topics`, and keep current fields. Build the vectorizer corpus from:

```python
f"{chunk.title}\n{chunk.summary}\n{chunk.content}\n{' '.join(chunk.trigger_features)}"
```

In `refresh()`, load through `load_knowledge_catalog()`. When `include_for_guidance=False`, keep only chunks whose `include_in_similar_cases` is true; when it is true, index every valid runtime chunk. Log catalog issues without logging source contents or OCR text.

For topic-aware calls:

```python
topic_overlap = set(topics) & set(chunk.action_topics)
topic_score = len(topic_overlap) / len(chunk.action_topics)
combined_score = (0.75 * lexical_score) + (0.25 * topic_score)
```

Filter situation first. Filter to chunks with topic overlap second. If no specific candidates exist, retry only `general_stop` chunks for the requested situation and replace the effective scoring topics with `("general_stop",)`; this gives the fallback a nonzero topic score even when lexical overlap is zero. Deduplicate by `source_url` after score sorting. For calls with no topics and no situation, preserve the previous TF-IDF-only score and legacy result ordering.

- [ ] **Step 4: Run selected and full backend tests**

```bash
cd backend
python -m pytest tests/test_retrieval.py tests/test_analysis_api.py -q
python -m pytest -q
```

Expected: all backend tests pass.

- [ ] **Step 5: Commit retrieval ranking**

```bash
git add backend/app/services/retrieval.py backend/tests/test_retrieval.py
git commit -m "feat: rank guidance by topic and tfidf"
```

---

### Task 5: Migrate Existing Data and Add Core Finance, Device, and Identity Guidance

**Files:**
- Modify: the five existing files in `backend/data/knowledge/`
- Create: source files 6–21 listed in Appendix A
- Modify: `backend/tests/test_knowledge_catalog.py`

**Interfaces:**
- Consumes: new `guidance_chunks` schema and strict validator.
- Produces: 21 unique official source documents and 49 atomic chunks covering transfer, card, identity, credential, malicious-app, smishing, impersonation, cash/voucher, and general-stop topics.

- [ ] **Step 1: Write a failing core-coverage test**

```python
from pathlib import Path

from app.services.knowledge_catalog import validate_knowledge_catalog


KNOWLEDGE_DIR = Path(__file__).resolve().parents[1] / "data" / "knowledge"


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
```

- [ ] **Step 2: Run and verify RED**

```bash
cd backend
python -m pytest tests/test_knowledge_catalog.py::test_core_guidance_topics_have_required_coverage -q
```

Expected: strict validation fails on legacy schemas and minimum counts.

- [ ] **Step 3: Migrate the five current files**

Convert each existing file to the new schema without changing its official source URL. Use the exact document/chunk IDs in Appendix A. Set `verified_at` to `2026-08-09`, preserve known publication dates, set `include_in_similar_cases` to the current value, and paraphrase only actions directly supported by the official page.

- [ ] **Step 4: Add source files 6–21 from Appendix A**

For each listed official page:

1. Open and verify the official page.
2. Create one JSON file using the listed filename/document ID.
3. Create exactly the listed chunk IDs and topics.
4. Use one to three concise steps per chunk.
5. Include phone contacts only when the source explicitly supports them.
6. Do not claim guaranteed refunds, guaranteed payment stops, or guaranteed criminal classification.

- [ ] **Step 5: Validate core data and run retrieval regressions**

```bash
cd backend
python -m pytest tests/test_knowledge_catalog.py::test_core_guidance_topics_have_required_coverage -q
python -m pytest tests/test_retrieval.py -q
```

Expected: core coverage and all retrieval tests pass.

- [ ] **Step 6: Commit core guidance data**

```bash
git add backend/data/knowledge backend/tests/test_knowledge_catalog.py
git commit -m "data: add core official response guidance"
```

---

### Task 6: Add Trade, Loan, Investment, Cash, and Police-Evidence Guidance

**Files:**
- Create: source files 22–30 listed in Appendix A
- Modify: `backend/tests/test_knowledge_catalog.py`

**Interfaces:**
- Consumes: strict catalog schema and source inventory.
- Produces: at least 30 unique official documents and 69 atomic chunks across all 13 controlled topics.

- [ ] **Step 1: Write the failing final catalog gate**

```python
def test_official_guidance_catalog_meets_final_scope() -> None:
    stats = validate_knowledge_catalog(KNOWLEDGE_DIR)

    assert stats.document_count >= 25
    assert stats.chunk_count >= 50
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
```

- [ ] **Step 2: Run and verify RED**

```bash
cd backend
python -m pytest tests/test_knowledge_catalog.py::test_official_guidance_catalog_meets_final_scope -q
```

Expected: at least one specialized topic is missing or the final source/chunk requirement is unmet.

- [ ] **Step 3: Add source files 22–30 from Appendix A**

Follow the same evidence and wording rules as Task 5. Distinguish criminal-report guidance from ordinary consumer disputes: ECRM sources support police-report steps, while Korea Consumer Agency/Consumer24 sources support platform evidence and consumer consultation. For investment/new-scam sources, state that the user should stop further transfer and contact the financial company/1394; do not promise that every new scam qualifies for statutory victim-refund procedures.

- [ ] **Step 4: Run strict validation and the catalog suite**

```bash
cd backend
python scripts/validate_knowledge_catalog.py
python -m pytest tests/test_knowledge_catalog.py -q
```

Expected: JSON output reports at least 25 documents, 50 chunks, all 13 topics; tests pass.

- [ ] **Step 5: Commit specialized guidance data**

```bash
git add backend/data/knowledge backend/tests/test_knowledge_catalog.py
git commit -m "data: expand specialized official guidance"
```

---

### Task 7: Add 30-Scenario Search Evaluation and Enforce Quality Gates

**Files:**
- Create: `backend/tests/fixtures/guidance_retrieval_cases.json`
- Create: `backend/tests/test_guidance_evaluation.py`
- Modify if quality gates fail: metadata/content only in `backend/data/knowledge/*.json`
- Modify if a deterministic mapping is missing: `backend/app/services/retrieval.py`

**Interfaces:**
- Consumes: `AnalyzeRequest`, `guidance_topics_for()`, and topic-aware `KnowledgeRetriever.search()`.
- Produces: measured Top-1 accuracy, Top-3 recall, and safety-topic mismatch count.

- [ ] **Step 1: Write the failing fixture-presence test**

```python
import json
from pathlib import Path


FIXTURE_PATH = Path(__file__).parent / "fixtures" / "guidance_retrieval_cases.json"


def test_guidance_evaluation_fixture_has_thirty_cases() -> None:
    cases = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    assert len(cases) >= 30
    assert all(case["expected_topics"] for case in cases)
    assert all(case["expected_chunk_ids"] for case in cases)
```

- [ ] **Step 2: Run and verify RED**

```bash
cd backend
python -m pytest tests/test_guidance_evaluation.py -q
```

Expected: fixture file not found.

- [ ] **Step 3: Create the 30 exact evaluation cases from Appendix B**

Use this JSON shape:

```json
{
  "case_id": "transfer_completed",
  "request": {
    "situation": "victimized",
    "answers": {"financial_loss": "transfer"}
  },
  "query": "계좌이체를 완료했고 방금 사기임을 알았습니다.",
  "expected_topics": ["transfer_stop", "police_evidence"],
  "expected_chunk_ids": ["fsc_voice_phishing_2026:transfer_aftercare"],
  "forbidden_top_topics": ["online_trade", "investment_crypto"],
  "safety_critical": true
}
```

- [ ] **Step 4: Write and run the aggregate quality test**

```python
from app.schemas import AnalyzeRequest
from app.services.retrieval import KnowledgeRetriever, guidance_topics_for


def test_guidance_retrieval_meets_quality_gates() -> None:
    cases = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    retriever = KnowledgeRetriever(include_for_guidance=True)
    top1_hits = 0
    top3_hits = 0
    safety_mismatches = []

    for case in cases:
        request = AnalyzeRequest(**case["request"])
        topics = guidance_topics_for(request)
        assert set(case["expected_topics"]).issubset(topics)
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

    assert top1_hits / len(cases) >= 0.80
    assert top3_hits / len(cases) >= 0.90
    assert safety_mismatches == []
```

Run:

```bash
cd backend
python -m pytest tests/test_guidance_evaluation.py -q
```

Expected: first run may fail the quality thresholds, which is the RED signal for ranking/data calibration.

- [ ] **Step 5: Tune only evidence-backed metadata and deterministic mappings until GREEN**

Allowed tuning:

- add missing Korean trigger features supported by the same source;
- correct topic/situation metadata;
- improve concise summaries to distinguish similar official actions;
- add a missing answer/OCR topic mapping;
- adjust no weights unless the fixture demonstrates a systematic issue across at least three cases.

Do not change expected results merely to match an irrelevant search result.

Run after each calibration:

```bash
cd backend
python -m pytest tests/test_guidance_evaluation.py -q
python -m pytest tests/test_retrieval.py tests/test_knowledge_catalog.py -q
```

- [ ] **Step 6: Commit evaluation gates**

```bash
git add backend/tests/fixtures/guidance_retrieval_cases.json backend/tests/test_guidance_evaluation.py backend/data/knowledge backend/app/services/retrieval.py
git commit -m "test: evaluate official guidance retrieval"
```

---

### Task 8: Route Each Action to the Correct Topic and Update Current Contacts

**Files:**
- Modify: `backend/app/services/analysis.py`
- Modify: `backend/tests/test_analysis_api.py`
- Modify: `frontend/app/page.tsx`

**Interfaces:**
- Consumes: topic-aware `KnowledgeRetriever.search()` and current `Action` schema.
- Produces: action-specific official sources, integrated contact `1394`, and correctly separated 112/1332/118 roles.

- [ ] **Step 1: Write failing API tests for action routing and contacts**

```python
def test_transfer_action_uses_transfer_sources_and_current_integrated_contact() -> None:
    response = client.post(
        "/api/analyze",
        json={
            "situation": "victimized",
            "answers": {"financial_loss": "transfer"},
        },
    )

    assert response.status_code == 200
    first_action = response.json()["actions"][0]
    assert "1394" in first_action["contact"]
    assert first_action["sources"]
    assert all(
        "transfer_stop" in source["action_topics"]
        for source in first_action["sources"]
    )


def test_qr_action_uses_smishing_guidance_and_118_step() -> None:
    response = client.post(
        "/api/analyze",
        json={
            "situation": "suspicious",
            "channels": ["web_qr"],
            "answers": {"digital_action": ["qr_scanned"]},
        },
    )

    assert response.status_code == 200
    action = response.json()["actions"][0]
    assert any("118" in step for step in action["steps"])
    assert all(
        "smishing_quishing" in source["action_topics"]
        for source in action["sources"]
    )


def test_loan_fee_request_uses_loan_guidance_on_verification_action() -> None:
    response = client.post(
        "/api/analyze",
        json={
            "situation": "suspicious",
            "channels": ["phone"],
            "answers": {"requested_action": ["upfront_fee"]},
        },
    )

    assert response.status_code == 200
    verification_action = next(
        action for action in response.json()["actions"]
        if action["title"] == "공식 기관에 직접 확인하기"
    )
    assert verification_action["sources"]
    assert all(
        "loan_fee" in source["action_topics"]
        for source in verification_action["sources"]
    )
```

Extend `GuidanceSource` in `backend/app/schemas.py` with `document_id`, `chunk_id`, and `action_topics` before these tests are committed if the fields are not already exposed by the response contract.

- [ ] **Step 2: Run and verify RED**

```bash
cd backend
python -m pytest tests/test_analysis_api.py -q
```

Expected: source metadata is missing and the transfer contact still lacks `1394`.

- [ ] **Step 3: Route actions with explicit topics**

Change the helper to:

```python
def official_sources_for(
    request: AnalyzeRequest,
    *terms: str,
    topics: tuple[str, ...],
) -> list[GuidanceSource]:
    query = f"{build_guidance_query(request)}\n{' '.join(terms)}"
    results = knowledge_retriever.search(
        query,
        top_k=2,
        topics=topics,
        situation=request.situation,
    )
    return [
        GuidanceSource(
            document_id=result.document_id,
            chunk_id=result.chunk_id,
            action_topics=list(result.action_topics),
            title=result.title,
            description=result.description,
            source_url=result.source_url,
            institution=result.institution,
            published_at=result.published_at,
            similarity=result.similarity,
        )
        for result in results
    ]
```

Use these action routes:

Import `guidance_topics_for` beside `build_guidance_query`. Add a small selector that keeps request topics in the controlled-list order, intersects them with the action's allowed topics, and uses the listed fallback only when the intersection is empty. Do not pass every request topic to every card.

```python
def action_topics_for(
    request: AnalyzeRequest,
    *,
    allowed: tuple[str, ...],
    fallback: tuple[str, ...],
) -> tuple[str, ...]:
    selected = tuple(
        topic for topic in guidance_topics_for(request)
        if topic in allowed
    )
    return selected or fallback
```

| Action | Allowed request topics | Empty-intersection fallback |
| --- | --- | --- |
| 거래 금융회사 즉시 연락 | `transfer_stop`, `card_payment`, `malicious_app`, `cash_voucher` | `transfer_stop` |
| 경찰 신고 안내 | `police_evidence` | `police_evidence` |
| 비밀번호·인증수단 점검 | `credential_exposure`, `identity_exposure`, `malicious_app` | `credential_exposure` |
| 추가 연락·입력 중단 | `transfer_stop`, `credential_exposure`, `identity_exposure`, `malicious_app`, `smishing_quishing`, `impersonation_verification`, `online_trade`, `loan_fee`, `investment_crypto`, `cash_voucher` | `general_stop` |
| 거래 내역 확인 | `transfer_stop`, `card_payment`, `identity_exposure` | `transfer_stop` |
| 링크·QR·앱 중단 | `smishing_quishing`, `malicious_app` | `smishing_quishing` |
| 공식 기관 직접 확인 | `impersonation_verification`, `online_trade`, `loan_fee`, `investment_crypto`, `cash_voucher`, `general_stop` | `general_stop` |

Set the main integrated contact copy to `전기통신금융사기 통합대응단 1394`. Keep `112` for immediate police emergencies, `1332` for FSS financial consultation, and `118` for KISA smishing/internet-security consultation.

- [ ] **Step 4: Update the urgent frontend CTA**

In `frontend/app/page.tsx`, change the red urgent CTA from `tel:1332`/`1332 전화하기` to `tel:1394`/`1394 통합 신고·상담`. Keep action-card contact text from the API. Do not imply that pressing the web link itself files a report.

- [ ] **Step 5: Verify backend and frontend GREEN**

```bash
cd backend
python -m pytest tests/test_analysis_api.py tests/test_guidance_evaluation.py -q

cd ../frontend
npm run typecheck
npm run build

cd ..
rg -n 'tel:1394|1394 통합 신고·상담' frontend/app/page.tsx
```

Expected: selected backend tests, typecheck, and build pass; `rg` finds both current CTA strings.

- [ ] **Step 6: Commit integration and contact update**

```bash
git add backend/app/schemas.py backend/app/services/analysis.py backend/tests/test_analysis_api.py frontend/app/page.tsx
git commit -m "feat: route official guidance by response action"
```

---

### Task 9: Document Catalog Maintenance and Run Final Verification

**Files:**
- Modify: `README.md`
- Modify: `backend/README.md`
- Modify: `docs/TEAM_HANDOFF.md`

**Interfaces:**
- Consumes: completed catalog, validation command, evaluation thresholds, and contact roles.
- Produces: reproducible maintenance instructions and final verified project state.

- [ ] **Step 1: Update documentation with exact commands and constraints**

Document:

- one JSON file per official source and multiple `guidance_chunks` per file;
- 13 controlled topics;
- metadata filtering plus 75/25 TF-IDF/topic score;
- `python scripts/validate_knowledge_catalog.py` command;
- at least 30 evaluation fixtures and 80% Top-1/90% Top-3 gates;
- current 1394/112/1332/118 roles;
- no live search, automatic crawl, embedding model, vector DB, or LLM;
- add/migrate existing files instead of creating a second RAG/retriever module.

- [ ] **Step 2: Run the strict catalog validator**

```bash
cd backend
python scripts/validate_knowledge_catalog.py
```

Expected: exit 0 and stats with at least 25 documents, 50 chunks, and all 13 topics.

- [ ] **Step 3: Run the full backend suite**

```bash
cd backend
python -m pytest -q
```

Expected: all tests pass. Report the existing Starlette/httpx deprecation warning if it remains.

- [ ] **Step 4: Run frontend typecheck and production build**

```bash
cd frontend
npm run typecheck
npm run build
```

Expected: both commands exit 0. Restore only Next.js-generated `next-env.d.ts` path churn if it occurs.

- [ ] **Step 5: Check repository hygiene**

```bash
git diff --check
git status --short
git diff --name-only
```

Expected: no whitespace errors; only intended implementation and documentation files are modified. The HWPX file and older untracked plan remain untouched.

- [ ] **Step 6: Commit documentation**

```bash
git add README.md backend/README.md docs/TEAM_HANDOFF.md
git commit -m "docs: explain official guidance maintenance"
```

---

## Appendix A: Official Source Inventory and Required Chunk IDs

Each row creates or migrates exactly one JSON file. `verified_at` is `2026-08-09`. Query-string tracking parameters may be removed only if the canonical official page still resolves.

| # | File / `document_id` | Official source URL | Required `chunk_id` → topic |
| ---: | --- | --- | --- |
| 1 | `fsc_voice_phishing.json` / `fsc_voice_phishing_2026` | `https://www.fsc.go.kr/po010101/86250` | `official_verification` → `impersonation_verification`; `loan_repayment_warning` → `loan_fee`; `guarantee_fee_warning` → `loan_fee`; `transfer_aftercare` → `transfer_stop`; `cash_voucher_warning` → `cash_voucher` |
| 2 | `kisa_smishing_quishing.json` / `kisa_smishing_quishing` | `https://www.kisa.or.kr/1020601` | `smishing_report_118` → `smishing_quishing`; `quishing_stop` → `smishing_quishing` |
| 3 | `police_cyber_fraud_types.json` / `police_ecrm_cyber_types` | `https://ecrm.police.go.kr/minwon/crs/quick/cyber1` | `direct_trade_classification` → `online_trade`; `shopping_mall_classification` → `online_trade` |
| 4 | `police_ecrm_evidence.json` / `police_ecrm_evidence` | `https://ecrm.police.go.kr/minwon/main` | `evidence_bundle` → `police_evidence`; `online_report` → `police_evidence`; `police_visit` → `police_evidence` |
| 5 | `police_malicious_app_case.json` / `police_malicious_app` | `https://www.police.go.kr/user/bbs/BD_selectBbs.do?q_bbsCode=1007&q_bbscttSn=20230831175858950` | `malicious_app_stop` → `malicious_app`; `remote_control_finance_pause` → `malicious_app` |
| 6 | `police_integrated_1394.json` / `police_integrated_1394` | `https://www.police.go.kr/user/bbs/BD_selectBbs.do?q_bbsCode=1002&q_bbscttSn=20260202072152883` | `integrated_contact` → `general_stop`; `recent_transfer_report` → `transfer_stop`; `suspicious_contact_report` → `impersonation_verification` |
| 7 | `fsc_smishing_security_2025.json` / `fsc_smishing_security_2025` | `https://www.fsc.go.kr/po010101/85338` | `link_stop` → `smishing_quishing`; `malicious_app_cleanup` → `malicious_app`; `personal_exposure_prevention` → `identity_exposure`; `transfer_stop` → `transfer_stop` |
| 8 | `fsc_crypto_compensation_smishing_2026.json` / `fsc_crypto_compensation_smishing_2026` | `https://www.fsc.go.kr/no010101/86271` | `compensation_link_stop` → `investment_crypto`; `crypto_message_report` → `smishing_quishing` |
| 9 | `fsc_voicephishing_one_stop_2023.json` / `fsc_voicephishing_one_stop_2023` | `https://www.fsc.go.kr/po010101/80830` | `emergency_report` → `transfer_stop`; `integrated_case_intake` → `police_evidence` |
| 10 | `fsc_malicious_app_response.json` / `fsc_malicious_app_response` | `https://www.fsc.go.kr/edu/news/83085` | `malicious_app_scan` → `malicious_app`; `phone_reset` → `malicious_app`; `account_payment_stop` → `transfer_stop` |
| 11 | `fsc_government_smishing_2024.json` / `fsc_government_smishing_2024` | `https://www.fsc.go.kr/po010103/81462` | `ceremony_link_stop` → `smishing_quishing`; `account_check_after_exposure` → `identity_exposure` |
| 12 | `fsc_smishing_response_2021.json` / `fsc_smishing_response_2021` | `https://www.fsc.go.kr/po010101/77296` | `smishing_consult_118` → `smishing_quishing`; `transfer_report` → `transfer_stop` |
| 13 | `ecrm_integrated_fincrime.json` / `ecrm_integrated_fincrime` | `https://ecrm.police.go.kr/minwon/crs/quick/minwon_notice_detail/12` | `personal_exposure_register` → `identity_exposure`, `credential_exposure`; `card_reissue` → `card_payment`; `msafer_check` → `identity_exposure`; `payinfo_check` → `identity_exposure`; `malware_scan` → `malicious_app` |
| 14 | `msafer_guide.json` / `msafer_guide` | `https://msafer.or.kr/protection_use/guide.do` | `line_status_check` → `identity_exposure`; `new_line_block` → `identity_exposure` |
| 15 | `msafer_usage.json` / `msafer_usage` | `https://msafer.or.kr/notice/detail.do?serial=1194` | `online_offline_apply` → `identity_exposure` |
| 16 | `payinfo_account_stop.json` / `payinfo_account_stop` | `https://www.payinfo.or.kr/gateAcct.html` | `all_account_stop` → `transfer_stop`; `account_loan_check` → `identity_exposure` |
| 17 | `privacy_leak_check.json` / `privacy_leak_check` | `https://kidc.eprivacy.go.kr` | `breach_lookup` → `credential_exposure` |
| 18 | `eprivacy_cleanup.json` / `eprivacy_cleanup` | `https://www.eprivacy.go.kr` | `signup_lookup_and_withdrawal` → `identity_exposure` |
| 19 | `rrncc_change.json` / `rrncc_change` | `https://www.rrncc.go.kr` | `resident_number_change` → `identity_exposure` |
| 20 | `crefia_card_loss.json` / `crefia_card_loss` | `https://customer.crefia.or.kr/common/forward.xx?url=%2Fcustomer%2Fguard%2FguardCreditcardLoss` | `card_bulk_report` → `card_payment`; `card_report_confirmation` → `card_payment` |
| 21 | `crefia_card_guide.json` / `crefia_card_guide` | `https://gongsi.crefia.or.kr/portal/financialProdInfo/cardProd` | `card_loss_prevention` → `card_payment`; `card_unauthorized_use` → `card_payment` |
| 22 | `ecrm_process.json` / `ecrm_process` | `https://ecrm.police.go.kr/minwon/crs/quick/process` | `report_sequence` → `police_evidence`; `representative_report_limit` → `police_evidence` |
| 23 | `ecrm_qna.json` / `ecrm_qna` | `https://ecrm.police.go.kr/minwon/crs/quick/qna` | `direct_trade_evidence` → `police_evidence`; `account_chat_evidence` → `police_evidence`; `recovery_options` → `police_evidence` |
| 24 | `ecrm_victim_relief.json` / `ecrm_victim_relief` | `https://ecrm.police.go.kr/minwon/crs/quick/vichelp` | `compensation_order` → `police_evidence`; `civil_recovery` → `police_evidence` |
| 25 | `kca_used_trade.json` / `kca_used_trade` | `https://www.kca.go.kr/smartconsumer/sub.do?menukey=7101&mode=view&no=1003195530` | `safe_payment` → `online_trade`; `victim_evidence` → `online_trade` |
| 26 | `consumer24_used_trade.json` / `consumer24_used_trade` | `https://www.consumer.go.kr/user/ftc/consumer/cnsmrBBS/740/selectInfoCDMGCSLCDetail.do?cntntsId=00000347&infoId=A1078576` | `trade_platform_dispute` → `online_trade` |
| 27 | `fsc_new_scam_2026.json` / `fsc_new_scam_2026` | `https://www.fsc.go.kr/po010105/86544` | `new_scam_bank_report` → `transfer_stop`; `investment_scam_hold` → `investment_crypto`; `new_scam_account_check` → `general_stop` |
| 28 | `fsc_new_scam_tf_2026.json` / `fsc_new_scam_tf_2026` | `https://www.fsc.go.kr/po010101/86991` | `scam_account_temporary_hold` → `transfer_stop`; `investment_romance_warning` → `investment_crypto` |
| 29 | `fsc_loan_voice_webtoon.json` / `fsc_loan_voice_webtoon` | `https://www.fsc.go.kr/no040104?cnId=590` | `loan_advance_fee` → `loan_fee`; `loan_transfer_stop` → `transfer_stop` |
| 30 | `police_voice_reconstruction.json` / `police_voice_reconstruction` | `https://www.police.go.kr/user/bbs/BD_selectBbs.do?q_bbsCode=1002&q_bbscttSn=1B000001120299000` | `institution_verify` → `impersonation_verification`; `loan_repayment_scam` → `loan_fee`; `cash_delivery_warning` → `cash_voucher` |

Appendix A defines 30 unique source documents and 69 required chunks. More chunks may be added only when the same source clearly supports a separate action.

---

## Appendix B: Required Evaluation Cases

Create these 30 case IDs with the listed intake signal, expected topics, and primary expected chunk. Add `police_evidence` to expected topics for victimized requests because `guidance_topics_for()` appends it.

| # | `case_id` | Intake signal | Primary expected chunk |
| ---: | --- | --- | --- |
| 1 | `transfer_completed` | victimized; `financial_loss=transfer` | `fsc_voice_phishing_2026:transfer_aftercare` |
| 2 | `unknown_card_payment` | victimized; `financial_loss=payment`; OCR “모르는 카드 결제 승인” | `crefia_card_guide:card_unauthorized_use` |
| 3 | `card_details_exposed` | victimized; `exposed_info=[card_details]` | `ecrm_integrated_fincrime:card_reissue` |
| 4 | `otp_exposed` | victimized; `exposed_info=[verification_code]` | `ecrm_integrated_fincrime:personal_exposure_register` |
| 5 | `credentials_exposed` | victimized; `exposed_info=[credentials]` | `privacy_leak_check:breach_lookup` |
| 6 | `identity_photo_exposed` | victimized; `exposed_info=[identity_document]` | `ecrm_integrated_fincrime:personal_exposure_register` |
| 7 | `phone_line_identity_risk` | victimized; OCR “내 명의 휴대폰이 개통됐습니다” | `msafer_guide:new_line_block` |
| 8 | `unknown_account_opened` | victimized; OCR “모르는 계좌와 대출이 개설됨” | `payinfo_account_stop:account_loan_check` |
| 9 | `malicious_app_installed` | victimized; `app_action=[installed]` | `fsc_smishing_security_2025:malicious_app_cleanup` |
| 10 | `remote_control_allowed` | victimized; `app_action=[remote_control]` | `police_malicious_app:remote_control_finance_pause` |
| 11 | `phone_abnormal_after_app` | victimized; `device_status=phone_abnormal` | `fsc_malicious_app_response:phone_reset` |
| 12 | `message_link_clicked` | suspicious; `digital_action=[link_clicked]` | `fsc_smishing_security_2025:link_stop` |
| 13 | `qr_scanned` | suspicious; `digital_action=[qr_scanned]` | `kisa_smishing_quishing:quishing_stop` |
| 14 | `attachment_opened` | suspicious; `digital_action=[attachment_opened]`; OCR “악성 앱 설치” | `kisa_smishing_quishing:smishing_report_118` |
| 15 | `law_enforcement_claim` | suspicious; `caller_claim=law_enforcement` | `police_voice_reconstruction:institution_verify` |
| 16 | `financial_institution_claim` | suspicious; `caller_claim=financial_institution` | `fsc_voice_phishing_2026:official_verification` |
| 17 | `family_impersonation` | suspicious; `caller_claim=family_or_friend` | `fsc_voice_phishing_2026:official_verification` |
| 18 | `used_trade_payment_sent` | victimized; `trade_status=payment_sent` | `kca_used_trade:victim_evidence` |
| 19 | `used_trade_missing_delivery` | victimized; `trade_status=delivery_missing` | `kca_used_trade:victim_evidence` |
| 20 | `off_platform_payment_request` | suspicious; `trade_status=seller_off_platform` | `kca_used_trade:safe_payment` |
| 21 | `loan_repayment_request` | suspicious; `requested_action=[loan_repayment]` | `police_voice_reconstruction:loan_repayment_scam` |
| 22 | `loan_upfront_fee_request` | suspicious; `requested_action=[upfront_fee]` | `fsc_loan_voice_webtoon:loan_advance_fee` |
| 23 | `investment_room_transfer` | victimized; OCR “투자리딩방 원금 보장 후 송금” | `fsc_new_scam_2026:investment_scam_hold` |
| 24 | `crypto_compensation_link` | suspicious; OCR “코인 오지급 보상 URL” | `fsc_crypto_compensation_smishing_2026:compensation_link_stop` |
| 25 | `cash_delivery_request` | suspicious; `financial_loss=cash_or_asset`; OCR “직원에게 현금 전달” | `police_voice_reconstruction:cash_delivery_warning` |
| 26 | `voucher_pin_request` | suspicious; OCR “상품권 핀번호 전송” | `fsc_voice_phishing_2026:cash_voucher_warning` |
| 27 | `police_report_evidence` | victimized; OCR “신고할 이체내역서와 대화내역” | `police_ecrm_evidence:evidence_bundle` |
| 28 | `online_report_sequence` | victimized; OCR “ECRM 온라인 신고 후 경찰서 방문” | `ecrm_process:report_sequence` |
| 29 | `ambiguous_contact` | suspicious; no answers; description “처음 보는 연락을 받음” | `police_integrated_1394:integrated_contact` |
| 30 | `legacy_transfer_answer` | victimized; legacy answer `transfer=네, 보냈어요` | `fsc_voice_phishing_2026:transfer_aftercare` |

For each case, `forbidden_top_topics` must list unrelated high-risk categories. At minimum:

- transfer/card/credential cases forbid `online_trade` and `investment_crypto` unless the intake explicitly contains those signals;
- app/link/QR cases forbid `loan_fee` and `online_trade`;
- online-trade cases forbid `malicious_app` and `credential_exposure` unless explicitly present;
- loan/investment cases forbid `card_payment`;
- ambiguous fallback forbids every specific topic and allows only `general_stop`.
