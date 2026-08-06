# 금융 SOS Next.js + FastAPI 이식 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Figma Make에서 생성된 Vite React 화면을 보존하면서 Next.js 프론트엔드와 FastAPI 분석 API 골격으로 분리한다.

**Architecture:** 기존 Figma 산출물은 `금융 SOS 웹사이트 디자인`에 그대로 둔다. 새 `frontend`는 Next.js App Router에서 화면 흐름을 실행하고, 새 `backend`는 FastAPI에서 분석 요청을 받는 경계를 제공한다. 이번 단계에서는 OCR·LLM·RAG 대신 검증 가능한 더미 분석 응답을 반환한다.

**Tech Stack:** Next.js, React, TypeScript, CSS, FastAPI, Pydantic, pytest

## Global Constraints

- 기존 Figma Make 폴더의 파일은 이동하거나 삭제하지 않는다.
- 프론트엔드는 화면 흐름과 접근성 있는 큰 버튼을 유지한다.
- 백엔드는 원본 이미지를 저장하지 않으며 이번 단계에서 외부 AI API를 호출하지 않는다.
- 분석 API 응답은 이후 OCR·RAG·LLM 구현으로 교체할 수 있는 명시적 JSON 구조를 사용한다.

---

### Task 1: Next.js frontend scaffold

**Files:**
- Create: `frontend/package.json`
- Create: `frontend/tsconfig.json`
- Create: `frontend/next-env.d.ts`
- Create: `frontend/next.config.ts`
- Create: `frontend/app/layout.tsx`
- Create: `frontend/app/page.tsx`
- Create: `frontend/app/globals.css`

**Interfaces:**
- Consumes: `금융 SOS 웹사이트 디자인/src/App.tsx`, `src/index.css`
- Produces: Next.js page at `/` with the existing home → upload → questions → analyzing → results flow.

- [ ] Copy the generated screen code into `app/page.tsx` and add `'use client'` because it uses React state and effects.
- [ ] Move global font and reset styles into `app/globals.css`.
- [ ] Add the minimum Next.js scripts and dependencies.
- [ ] Run `npm run build` and fix TypeScript or JSX errors.

### Task 2: FastAPI analysis boundary

**Files:**
- Create: `backend/app/main.py`
- Create: `backend/app/schemas.py`
- Create: `backend/app/services/analysis.py`
- Create: `backend/tests/test_analysis_api.py`
- Create: `backend/requirements.txt`

**Interfaces:**
- Consumes: situation, answers, and optional input metadata from the frontend.
- Produces: `POST /api/analyze` response with summary, risk level, signals, similar cases, and actions.

- [ ] Write API tests for health and structured analysis responses.
- [ ] Implement Pydantic request and response schemas.
- [ ] Implement deterministic demo analysis service without external calls.
- [ ] Add CORS for the local Next.js origin.
- [ ] Run `pytest` and verify the API tests pass.

### Task 3: Connect the frontend to FastAPI

**Files:**
- Modify: `frontend/app/page.tsx`
- Create: `frontend/.env.example`

**Interfaces:**
- Consumes: `NEXT_PUBLIC_API_BASE_URL` and the FastAPI `/api/analyze` contract.
- Produces: analysis requests after the question flow, with a safe fallback when the backend is unavailable.

- [ ] Submit the selected situation and answers to FastAPI.
- [ ] Keep the existing progress animation while the request is pending.
- [ ] Render API results when available and retain demo fallback for local UI work.
- [ ] Run the frontend build and backend tests together.

### Task 4: Developer documentation

**Files:**
- Create: `frontend/README.md`
- Create: `backend/README.md`
- Create: `README.md`

**Interfaces:**
- Documents: install, run, test, and local frontend/backend connection commands.

- [ ] Document separate commands for `frontend` and `backend`.
- [ ] Document that OCR, RAG, and LLM are placeholders in this migration.
- [ ] Document the next integration boundary for PaddleOCR and retrieval.

### Task 5: Verification

**Files:**
- Verify: `frontend`
- Verify: `backend`

- [ ] Run `npm run build` in `frontend`.
- [ ] Run `pytest` in `backend`.
- [ ] Confirm no source files in the original Figma folder were modified.
- [ ] Confirm the frontend API URL is configurable through `.env.local`.
