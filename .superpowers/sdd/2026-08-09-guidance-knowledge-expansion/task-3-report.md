# Task 3 Report — Deterministic Guidance Topic Derivation

Date: 2026-08-09

Scope:
- Modified `backend/app/services/retrieval.py`
- Modified `backend/tests/test_retrieval.py`
- Preserved unrelated untracked files, including the HWPX file and older plan document

Summary:
- Added `guidance_topics_for(request: AnalyzeRequest) -> tuple[str, ...]`
- Implemented deterministic topic derivation from structured answers plus masked free text
- Preserved legacy prototype answer mappings for `transfer` and `personal_info`
- Appended `police_evidence` for victimized situations
- Returned topics in canonical allowed-topic order, with `general_stop` fallback only when no specific topic matched

Implemented mappings:
- Exact answer-value mappings for `financial_loss`, `exposed_info`, `app_action`, `digital_action`, `requested_action`, and `trade_status`
- `caller_claim` mappings to `impersonation_verification` and `online_trade`
- `device_status` compromise mappings to `malicious_app`
- Free-text keyword mappings from masked `additional_info` values plus masked `ocr_text`

TDD evidence:

1. RED — tests added first, then executed before implementation

Command:

```bash
cd backend && python -m pytest tests/test_retrieval.py -q
```

Output:

```text
==================================== ERRORS ====================================
___________________ ERROR collecting tests/test_retrieval.py ___________________
ImportError while importing test module '/Users/yun/Study/금융_AI_Challenge/backend/tests/test_retrieval.py'.
Hint: make sure your test modules/packages have valid Python names.
Traceback:
/opt/anaconda3/lib/python3.13/importlib/__init__.py:88: in import_module
    return _bootstrap._gcd_import(name[level:], package, level)
tests/test_retrieval.py:5: in <module>
    from app.services.retrieval import (
E   ImportError: cannot import name 'guidance_topics_for' from 'app.services.retrieval' (/Users/yun/Study/금융_AI_Challenge/backend/app/services/retrieval.py)
=========================== short test summary info ============================
ERROR tests/test_retrieval.py
!!!!!!!!!!!!!!!!!!!! Interrupted: 1 error during collection !!!!!!!!!!!!!!!!!!!!
1 error in 1.56s
```

2. GREEN — minimal implementation added, then retrieval tests rerun

Command:

```bash
cd backend && python -m pytest tests/test_retrieval.py -q
```

Output:

```text
..................                                                       [100%]
18 passed in 1.47s
```

Test coverage added:
- combined victimized answer mappings
- OCR keyword mapping for investment/voucher signals
- multi-topic requested-action handling
- masked additional-info mapping for identity exposure
- legacy prototype answer compatibility
- `general_stop` fallback

Notes:
- No LLM, embeddings, vector DB, crawling, or unrelated refactors were added
- Raw screenshot/OCR content is not stored or logged; keyword mapping uses masked text only

Commit:
- `feat: derive official guidance topics`
