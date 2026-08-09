# Task 2 Report — Strict Guidance Catalog Validation

## Status

Completed on August 9, 2026.

Task 2 was implemented on top of the requested Task 1 baseline commit `d3ff042` by extending the shared knowledge catalog loader with strict runtime-safe validation and by adding a CLI validator for the official guidance catalog directory.

## What changed

- Updated `backend/app/services/knowledge_catalog.py` to:
  - keep legacy `content` documents readable at runtime
  - reject invalid new-schema documents at the document level
  - reject invalid new-schema chunks at the chunk level
  - record issue codes for malformed new-schema content
  - add `CatalogStats`, `CatalogValidationError`, and `validate_knowledge_catalog(...)`
- Updated `backend/tests/test_knowledge_catalog.py` with strict-validation and runtime-exclusion coverage.
- Added `backend/scripts/validate_knowledge_catalog.py` as a thin CLI wrapper over `validate_knowledge_catalog(...)`.

## TDD record

### RED

Command:

```bash
cd backend
python -m pytest tests/test_knowledge_catalog.py -q
```

Observed output:

```text

==================================== ERRORS ====================================
_______________ ERROR collecting tests/test_knowledge_catalog.py _______________
ImportError while importing test module '/Users/yun/Study/금융_AI_Challenge/backend/tests/test_knowledge_catalog.py'.
Hint: make sure your test modules/packages have valid Python names.
Traceback:
/opt/anaconda3/lib/python3.13/importlib/__init__.py:88: in import_module
    return _bootstrap._gcd_import(name[level:], package, level)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
tests/test_knowledge_catalog.py:5: in <module>
    from app.services.knowledge_catalog import (
E   ImportError: cannot import name 'CatalogValidationError' from 'app.services.knowledge_catalog' (/Users/yun/Study/금융_AI_Challenge/backend/app/services/knowledge_catalog.py)
=========================== short test summary info ============================
ERROR tests/test_knowledge_catalog.py
!!!!!!!!!!!!!!!!!!!! Interrupted: 1 error during collection !!!!!!!!!!!!!!!!!!!!
1 error in 0.07s
```

### GREEN

Command:

```bash
cd backend
python -m pytest tests/test_knowledge_catalog.py -q
```

Observed output:

```text
..........                                                               [100%]
10 passed in 0.02s
```

## Constraint checks

- Runtime loading remains tolerant of legacy `content` documents.
- Invalid new-schema documents/chunks are excluded from runtime results and issue-coded.
- Strict validation rejects legacy schema until migration is complete.
- Strict validation enforces HTTPS URLs, ISO `YYYY-MM-DD` verified dates, uniqueness, allowed topics/situations, and minimum document/chunk counts.
- The CLI targets `backend/data/knowledge`, prints JSON stats on success, prints issues to stderr on failure, and exits nonzero on failure.
- No embeddings, vector DB, LLM, crawling, screenshot persistence, OCR logging, or unrelated refactors were added.
- The unrelated HWPX file and older untracked plan were left untouched.
