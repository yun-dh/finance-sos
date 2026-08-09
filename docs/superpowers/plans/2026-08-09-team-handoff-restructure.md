# TEAM_HANDOFF Restructure Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rewrite `docs/TEAM_HANDOFF.md` so a teammate or Codex task can understand the current `main` implementation, completed work, four known important defects, reuse rules, and next execution order without relying on conversation history.

**Architecture:** Keep one canonical handoff document organized from immediate status to implementation details. Separate completed functionality, known defects, and future roadmap so that merged work is not mistaken for planned work. Derive every metric, path, and command from the current repository and do not modify application code.

**Tech Stack:** Markdown, Git, `rg`, FastAPI/pytest verification, Next.js/TypeScript verification.

## Global Constraints

- Modify only `docs/TEAM_HANDOFF.md` after this plan is committed.
- Preserve the approved design in `docs/superpowers/specs/2026-08-09-team-handoff-restructure-design.md`.
- State that the functional merge commit is `e566844` and the documentation starting point is `1f9e05c`.
- State the verified catalog size as 30 documents, 69 chunks, and 13 controlled topics.
- State the latest baseline as 79 backend tests passing with one existing Starlette/httpx warning; frontend typecheck and production build pass.
- Label the four reviewed defects as known, already merged, and not yet fixed.
- Do not claim that the service confirms fraud, files reports, stops payments, stores original screenshots, uses an LLM, uses embeddings/vector DB, crawls automatically, or searches the live web.
- Preserve the module-reuse rule: extend `OCRService`, `CaseRetriever`, `KnowledgeRetriever`, `analyze_case()`, and `requestAnalysis()` before creating new modules.
- Keep contact roles distinct: 1394 integrated report/consultation, 112 police emergency, 1332 FSS consultation, 118 KISA security consultation.
- Do not stage or commit the HWPX, the older untracked case-retrieval plan, generated `next-env.d.ts`, caches, or dependency directories.

---

### Task 1: Rewrite the canonical team handoff

**Files:**
- Modify: `docs/TEAM_HANDOFF.md`
- Reference: `docs/superpowers/specs/2026-08-09-team-handoff-restructure-design.md`
- Reference: `README.md`
- Reference: `backend/README.md`
- Reference: `backend/app/services/analysis.py`
- Reference: `backend/app/services/retrieval.py`
- Reference: `backend/app/services/knowledge_catalog.py`
- Reference: `frontend/lib/api.ts`
- Reference: `frontend/app/page.tsx`

**Interfaces:**
- Consumes: current Git state, current verification results, existing API/retrieval modules, and the approved four-defect review.
- Produces: one accurate `docs/TEAM_HANDOFF.md` that is the starting document for teammate and Codex work.

- [ ] **Step 1: Capture the stale-document RED evidence**

Run:

```bash
rg -n '539e9c2|Backend: `24 passed`|## 11\.|낮은 유사도.*걸러' docs/TEAM_HANDOFF.md
```

Expected: the command finds the old main commit, stale 24-test count, duplicate section number, and unsupported low-similarity filtering claim. These matches prove the existing document needs replacement.

- [ ] **Step 2: Confirm the four required defects are absent or incomplete**

Run:

```bash
rg -n 'seller_off_platform|build_guidance_query|15초|공식기관 호스트|허용 목록' docs/TEAM_HANDOFF.md
```

Expected: the document does not contain a complete section covering all four defects and their acceptance criteria.

- [ ] **Step 3: Replace the document with the approved structure**

Rewrite `docs/TEAM_HANDOFF.md` with these exact top-level sections in order:

```markdown
# 금융 SOS 팀 인수인계
## 1. 지금 먼저 확인할 것
## 2. 서비스와 사용자 흐름
## 3. 현재 완료된 기능
## 4. 이번 main 병합에서 변경된 사항
## 5. 알려진 중요 문제 — 다음 작업 P0
## 6. 시스템 구조와 데이터 흐름
## 7. 반드시 재사용할 모듈
## 8. API 계약
## 9. 공식 지식 카탈로그 유지보수
## 10. 실행과 검증
## 11. 후속 로드맵
## 12. 추천 작업 분담
## 13. Codex 작업 체크리스트
## 14. 브랜치·커밋 규칙
## 15. 현재 결론
```

The content must include all of the following:

- Quick status: `main` is pushed to GitHub; functional merge `e566844`; documentation base `1f9e05c`; 79 backend tests; frontend typecheck/build; 30/69/13 catalog statistics.
- User flow: situation selection, multi-channel intake, optional screenshots/information, conditional questions, OCR/masking, risk signals, similar cases, official action sources.
- Completed changes: victimized flow, atomic strict catalog, exact official sources, topic-aware 75/25 retrieval, 30 fixtures, action-specific source IDs/topics, 1394 CTA and 112/1332/118 separation, current README maintenance instructions.
- Honest evaluation note: reported Top-1 96.7% and Top-3 100% use fixture-authored query text and therefore do not yet prove the production action query path.
- Four P0 defects, each with status, symptom, impact, related files, required change, and acceptance criteria:
  1. `trade_status` risk: `seller_off_platform` → caution; `payment_sent`, `delivery_missing`, `seller_disappeared` → urgent; backend and frontend fallback match.
  2. Production query evaluation: derive the query from `AnalyzeRequest` with `build_guidance_query()` and add representative `/api/analyze` action-source contracts while preserving Top-1 ≥80%, Top-3 ≥90%, zero safety mismatch.
  3. Request timeout: both JSON and multipart analysis requests abort after 15 seconds, fall back safely, and always clear pending state.
  4. Official source hosts: exact reviewed host allowlist, reject deceptive suffix hosts, credential-bearing URLs, and non-HTTPS URLs.
- Architecture: original images remain memory-only; masked OCR feeds rules and retrieval; `CaseRetriever` finds similar cases; `KnowledgeRetriever` finds official response evidence; `analyze_case()` composes the response.
- Reuse rules: no new `rag.py`, `vector_search.py`, alternate OCR initialization, duplicate risk service, or duplicate analysis endpoint without a documented responsibility gap.
- API responsibilities for `/health`, `/api/ocr`, `/api/analyze`, and `/api/analyze-with-attachments`.
- Catalog format and validator/evaluation/full-test commands.
- Local execution commands for FastAPI and Next.js, including `NEXT_PUBLIC_API_BASE_URL`.
- P1/P2 backlog for source-link checks, catalog update automation, privacy/logging review, senior-friendly UX, Docker/CORS/deployment, and optional masked-output-only LLM explanation.
- Team split and a start-of-task checklist that begins by reading README files and searching existing OCR/retrieval/analysis functions.

- [ ] **Step 4: Verify stale statements are gone**

Run:

```bash
rg -n '539e9c2|Backend: `24 passed`|## 11\.|낮은 유사도.*걸러' docs/TEAM_HANDOFF.md
```

Expected: no output.

- [ ] **Step 5: Verify current status and all P0 defects are present**

Run:

```bash
rg -n 'e566844|1f9e05c|79 passed|30개 문서|69개 청크|13개|seller_off_platform|build_guidance_query|15초|허용 목록|1394|112|1332|118' docs/TEAM_HANDOFF.md
```

Expected: every required status, metric, defect marker, and official contact appears in the correct section.

- [ ] **Step 6: Verify referenced files and repository commands**

Run:

```bash
rg --files backend frontend docs | rg '(^|/)(analysis.py|retrieval.py|knowledge_catalog.py|ocr.py|api.ts|page.tsx|TEAM_HANDOFF.md)$'
```

Expected: all referenced implementation files and the handoff document exist.

Run:

```bash
cd backend
PYTHONPATH=. python scripts/validate_knowledge_catalog.py
python -m pytest -q
```

Expected: 30 documents, 69 chunks, 13 topics, and 79 passing backend tests with only the known Starlette/httpx warning.

Run:

```bash
cd ../frontend
npm run typecheck
npm run build
```

Expected: TypeScript and production build succeed. If the worktree uses shared dependencies, connect them only as an ignored local setup artifact and remove that artifact before staging.

- [ ] **Step 7: Run document and repository hygiene checks**

Run:

```bash
git diff --check
git status --short
git diff --name-only HEAD
```

Expected: no whitespace errors; `docs/TEAM_HANDOFF.md` is the only product file modified; no dependency directory, generated file, HWPX, cache, or unrelated plan is staged.

- [ ] **Step 8: Commit the rewritten handoff**

Run:

```bash
git add docs/TEAM_HANDOFF.md
git commit -m "docs: refresh team handoff status"
```

Expected: the commit contains only `docs/TEAM_HANDOFF.md`.

- [ ] **Step 9: Request a read-only review**

Review the design, this plan, and the implementation commit. The reviewer must verify current metrics, four P0 defects and acceptance criteria, module-reuse rules, contact roles, command accuracy, and absence of stale claims. Fix Critical and Important documentation findings before integration.

