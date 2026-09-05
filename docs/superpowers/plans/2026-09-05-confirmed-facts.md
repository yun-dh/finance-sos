# Confirmed Facts Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ensure confirmed intake facts are preserved and shared by ECRM classification and report drafting.

**Architecture:** Extract the existing fact-atom builder into a canonical request-to-facts path, including caller identity and all confirmed answer groups. Keep consumer-specific section tags, while giving ECRM classification a complete evidence view. Luna remains responsible for choosing the official subtype.

**Tech Stack:** FastAPI, Pydantic, Python pytest, OpenAI Responses API.

**Spec:** `docs/superpowers/specs/2026-09-05-confirmed-facts-design.md`

## Global Constraints

- Never infer an unconfirmed fact.
- Exclude empty and `unknown` values.
- Preserve masked OCR and literal evidence validation.
- Do not add a client-side ECRM subtype rule engine.

### Task 1: Expand canonical confirmed fact coverage

**Files:**
- Modify: `backend/app/services/llm_report_draft.py`
- Test: `backend/tests/test_ecrm_type_recommendation.py`

- [x] Add a failing test asserting `caller_claim=trade_seller` appears in the classifier incident facts and that unknown values do not.
- [x] Run the targeted test and confirm it fails because the current fact builder omits `caller_claim`.
- [x] Add an explicit confirmed-answer fact mapping for caller identity and audit all answer maps for the ECRM-relevant fields.
- [x] Run the targeted tests and confirm they pass.

### Task 2: Keep consumers on the canonical fact path

**Files:**
- Modify: `backend/app/services/llm_ecrm_crime_type.py`
- Modify: `backend/app/services/llm_report_draft.py`
- Test: `backend/tests/test_ecrm_type_recommendation.py`

- [x] Add a regression test covering seller, online trade, payment sent, and delivery-missing facts together.
- [x] Make the ECRM context consume the canonical facts without reintroducing feature-specific omissions.
- [x] Run ECRM tests and the report-draft tests.

### Task 3: Full verification and commit

- [x] Run `python -m pytest -q`.
- [x] Run frontend tests, typecheck, and `git diff --check`.
- [ ] Review the staged diff and commit the implementation.
