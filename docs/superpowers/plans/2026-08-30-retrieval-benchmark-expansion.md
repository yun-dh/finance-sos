# Retrieval Benchmark Expansion Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the existing 24-scenario benchmark executable from the backend and add a 100-scenario retrieval-only benchmark for RAG tuning.

**Architecture:** Preserve the existing end-to-end benchmark as the product regression suite. Add a separate retrieval evaluator that calls `CaseRetriever` directly, records Top-1/Top-3, false-match, abstention, and forbidden-family metrics, and reads a checked-in fixture grouped by evaluation purpose.

**Tech Stack:** Python 3.13, pytest, Pydantic, scikit-learn TF-IDF retriever, JSON fixtures.

**Spec:** User-approved 2026-08-30 chat design: preserve 24 integration scenarios; add a 100-case retrieval-only suite with representative fraud, hard negatives, normal/sparse inputs, and internal-catalog misses.

## Global Constraints

- Do not change production retrieval scoring in this task.
- Keep the 24-scenario end-to-end fixture unchanged.
- Do not invoke external LLM or web-search APIs during benchmark execution.
- Every positive expected case ID must exist in the active official case catalog.
- Normal, sparse, and catalog-miss scenarios must expect no internal case.

---

### Task 1: Make the existing integration benchmark executable from the backend

**Files:**
- Create: `backend/evaluation/__init__.py`
- Create: `backend/evaluation/benchmark.py`
- Create: `backend/tests/fixtures/evaluation_benchmark.json`
- Create: `backend/tests/test_evaluation_benchmark.py`

**Interfaces:**
- Produces `load_benchmark()` and `evaluate_benchmark()` for the existing 24-case fixture.
- The fixture remains at exactly 24 scenarios with the existing 18 fraud / 6 normal contract.

- [ ] **Step 1: Write failing import and fixture-contract tests.**

```python
from evaluation.benchmark import load_benchmark

def test_existing_integration_fixture_is_loadable():
    document = load_benchmark()
    assert len(document["scenarios"]) == 24
```

- [ ] **Step 2: Run the test and verify it fails because `evaluation` is absent.**

Run: `cd backend && pytest -q tests/test_evaluation_benchmark.py`

- [ ] **Step 3: Copy the reviewed evaluator and fixture into the backend paths without changing evaluator behavior.**

- [ ] **Step 4: Re-run the test and verify the fixture validates.**

Run: `cd backend && pytest -q tests/test_evaluation_benchmark.py`

### Task 2: Add a retrieval-only evaluator with strict fixture validation

**Files:**
- Create: `backend/evaluation/retrieval_benchmark.py`
- Test: `backend/tests/test_retrieval_benchmark.py`

**Interfaces:**
- Consumes a JSON document with `version` and `scenarios`.
- Produces `load_retrieval_benchmark(path)`, `evaluate_retrieval_benchmark(document)`, and `aggregate_retrieval_metrics(results)`.

- [ ] **Step 1: Write failing tests for fixture validation and direct retrieval scoring.**

```python
def test_retrieval_fixture_requires_exactly_one_hundred_scenarios():
    with pytest.raises(RetrievalBenchmarkValidationError):
        validate_retrieval_benchmark({"version": "1.0", "scenarios": []})

def test_catalog_miss_requires_no_internal_case():
    result = evaluate_retrieval_scenario(catalog_miss_scenario())
    assert result["passed"] is True
```

- [ ] **Step 2: Run the tests and verify they fail because the evaluator does not exist.**

Run: `cd backend && pytest -q tests/test_retrieval_benchmark.py`

- [ ] **Step 3: Implement validation, direct `CaseRetriever` execution, and metrics.**

- [ ] **Step 4: Re-run the retrieval evaluator tests.**

Run: `cd backend && pytest -q tests/test_retrieval_benchmark.py`

### Task 3: Add reviewed 100-scenario retrieval fixture and report command

**Files:**
- Create: `backend/tests/fixtures/retrieval_benchmark_100.json`
- Create: `backend/scripts/run_retrieval_benchmark.py`
- Create: `benchmark/retrieval-benchmark.md`
- Test: `backend/tests/test_retrieval_benchmark.py`

**Interfaces:**
- Fixture groups: `representative_fraud` 60, `hard_negative` 20, `normal_or_sparse` 15, `catalog_miss` 5.
- CLI writes JSON and Markdown reports and returns nonzero only for fixture validation errors, not product-quality misses.

- [ ] **Step 1: Write failing tests for the 100-case distribution and report output.**

```python
def test_retrieval_fixture_has_reviewed_group_distribution():
    document = load_retrieval_benchmark()
    assert Counter(item["group"] for item in document["scenarios"]) == {
        "representative_fraud": 60,
        "hard_negative": 20,
        "normal_or_sparse": 15,
        "catalog_miss": 5,
    }
```

- [ ] **Step 2: Run the test and verify it fails because the fixture is absent.**

Run: `cd backend && pytest -q tests/test_retrieval_benchmark.py`

- [ ] **Step 3: Add source-grounded, manually reviewable scenarios and the CLI report.**

- [ ] **Step 4: Run fixture tests, full backend suite, and the CLI report.**

Run: `cd backend && pytest -q tests/test_retrieval_benchmark.py && pytest -q && python scripts/run_retrieval_benchmark.py`

### Task 4: Document the baseline and handoff

**Files:**
- Modify: `README.md`
- Modify: `backend/README.md`
- Create: `benchmark/retrieval-benchmark-baseline.md`

- [ ] **Step 1: Document the difference between 24-case integration regression and 100-case retrieval evaluation.**
- [ ] **Step 2: Record current metrics and the explicit limitation that scenario text is evaluation input, not new official case data.**
- [ ] **Step 3: Verify `git diff --check` and commit only benchmark files.**
