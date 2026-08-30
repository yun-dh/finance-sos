# Prioritized Response Action Plan Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 복합 금융피해 입력에서 확인된 조치를 누락하지 않으면서 첫 행동 하나를 강조하고 후속 행동을 최대 세 개까지 안전 순서로 제공한다.

**Architecture:** `analysis.py`는 위험도·신호·유사 사례·외부 조회와 최종 응답 조합만 담당하고, 새 `action_plan.py`가 사실 파생, 행동 후보 생성, 병합·정렬, 템플릿·연락처·공식 근거 결합을 전담한다. 백엔드가 반환한 배열 순서를 프런트엔드가 그대로 표시하며, 벤치마크는 제목 대신 안정적인 `action_id`와 행동별 근거·연락처를 평가한다.

**Tech Stack:** Python 3.11+, FastAPI, Pydantic v2, pytest, scikit-learn TF-IDF retrieval, TypeScript 5.7, React 19, Next.js 16, Node test runner

**Spec:** `docs/superpowers/specs/2026-08-30-prioritized-response-action-plan-design.md`

## Global Constraints

- 제품 코드 기준본은 첨부 ZIP의 깨끗한 `main@eccd917`이다. 현재 문서 작업 폴더의 제품 파일은 기준본과 다르고 `.git` 메타데이터도 완전하지 않으므로, 구현은 ZIP 저장소에서 만든 격리 작업공간이나 그와 해시가 일치하는 유효한 Git 작업공간에서 시작한다.
- 실행 시작 시 `git rev-parse HEAD`, `git status --short`, 핵심 파일 해시를 확인한다. 사용자 변경이 있는 폴더를 덮어쓰거나 `git reset --hard`, `git checkout --`로 정리하지 않는다.
- 각 작업은 테스트를 먼저 추가해 실패를 확인하고, 해당 테스트를 통과시키는 최소 구현만 한 뒤 관련 회귀 테스트를 실행한다.
- 행동 ID, 우선순위, 단계, 연락처, 출처 주제는 검수된 규칙만 결정한다. LLM은 이 필드를 생성·삭제·재정렬하지 않는다.
- 사용자 명시 답변이 OCR·자유 입력보다 우선한다. 특히 `financial_loss=none`을 OCR의 `송금 완료` 문구가 뒤집지 못한다.
- 행동은 항상 1~4개이며 배열 첫 원소만 대표 행동이다. 프런트엔드는 `priority`로 서버 배열을 재정렬하지 않는다.
- `contact`는 이번 변경에서 제거하지 않는다. 서버가 `contacts[0]`을 `"{label} {value}"`로 직렬화해 legacy 값을 만들고, 새 프런트엔드는 `contacts` 우선·`contact` fallback으로 표시한다.
- 네트워크·LLM·공식 근거 검색이 실패해도 규칙 행동은 남아야 한다. 로그에는 행동 ID, 우선순위, 주제, 오류 코드만 기록하고 요청 원문·OCR·계좌·전화번호를 기록하지 않는다.
- 사례 검색 Top-1·Top-3 개선, OCR 재설계, Question Bank 재설계, 자동 신고·지급정지 실행은 이 계획의 범위 밖이다.
- Windows pytest 임시 폴더 권한 문제가 재현되면 저장소 내부의 무시된 `.pytest-review-run`을 `--basetemp`로 지정하고, 환경 오류와 코드 회귀를 구분해 기록한다.

## File Structure and Responsibilities

| Path | Change | Responsibility |
| --- | --- | --- |
| `backend/app/schemas.py` | Modify | `ActionId`, `ActionContact`, 확장된 `Action` API 계약 |
| `backend/app/services/official_contacts.py` | New | 연락처 JSON 로드·검증·`ActionContact` 변환 |
| `backend/data/official_response_contacts.json` | New | 검수된 9개 공식 연락처 레지스트리 |
| `backend/app/services/action_plan.py` | New | 사실 파생, 후보 생성, 병합·정렬, 템플릿 렌더링, fallback |
| `backend/app/services/analysis.py` | Modify | 외부 조회 후 행동 계획 호출 및 최종 응답 조합 |
| `backend/app/services/retrieval.py` | Modify | 행동별 주제 제한을 지키는 공식 근거 조회 |
| `backend/tests/test_action_plan.py` | New | 연락처·사실·후보·행동 계획 단위 계약 |
| `backend/tests/test_analysis_api.py` | Modify | 다중 행동 API, 외부 조회, 오류·LLM 독립성 회귀 |
| `backend/tests/test_guidance_evaluation.py` | Modify | 특정 주제 검색 실패 시 다른 주제로 대체하지 않는 계약 |
| `frontend/lib/api.ts` | Modify | `ActionId`, `ActionContact`, `AnalysisAction` 타입 |
| `frontend/lib/action-plan.ts` | New | 서버 순서를 보존하는 표시 helper와 실패 시 공통 안전 안내 |
| `frontend/tests/action-plan.test.ts` | New | 그룹·대표 행동·연락처 URL·fallback 상수 단위 테스트 |
| `frontend/app/page.tsx` | Modify | 대표 행동 강조, 후속 접기, 구조화 연락처, 출처 실패, API 실패 화면 |
| `frontend/tests/result-layout.test.ts` | Modify | 결과 섹션 순서와 접근성·안정 key 정적 계약 |
| `benchmark/run_evaluation_benchmark.py` | Modify | 최상위 `benchmark/`와 `backend/` import·기본 경로 복구 |
| `benchmark/benchmark.py` | Modify | 안정 ID 기반 다중 행동 validator·scorer·metric·report |
| `benchmark/evaluation_benchmark.json` | Modify | 24개 시나리오를 새 안내 계약으로 마이그레이션하고 8개 필수 케이스 보장 |
| `benchmark/test_evaluation_benchmark.py` | Modify | 새 fixture·지표·runner 계약 테스트 |
| `README.md`, `backend/README.md`, `docs/TEAM_HANDOFF.md` | Modify | 실제 API·실행 명령·검증 결과·남은 한계 동기화 |

## Stable Contract Inventory

`ActionId`는 아래 14개 값만 허용한다.

```python
from typing import Literal, get_args


ActionId = Literal[
    "isolate_compromised_device",
    "request_transfer_stop",
    "block_card_payment",
    "stop_cash_or_asset_handoff",
    "protect_credentials",
    "prevent_identity_misuse",
    "protect_credentials_and_identity",
    "secure_multiple_financial_channels",
    "preserve_evidence_and_report",
    "handle_online_trade_case",
    "stop_suspicious_link_or_app",
    "verify_impersonated_entity",
    "stop_suspicious_payment_request",
    "general_safe_verification",
]
ALLOWED_ACTION_IDS = frozenset(get_args(ActionId))
```

안전 정렬 가중치는 다음처럼 고정한다.

| Weight | Action |
| ---: | --- |
| 10 | `isolate_compromised_device` |
| 20 | `secure_multiple_financial_channels` |
| 21 | `request_transfer_stop` |
| 22 | `block_card_payment` |
| 23 | `stop_cash_or_asset_handoff` |
| 30 | `protect_credentials_and_identity` |
| 31 | `protect_credentials` |
| 32 | `prevent_identity_misuse` |
| 40 | `handle_online_trade_case` when victimized |
| 41 | `preserve_evidence_and_report` |
| 50 | `stop_suspicious_link_or_app` |
| 51 | `stop_suspicious_payment_request` |
| 52 | `verify_impersonated_entity` |
| 60 | `general_safe_verification` |

연락처 레지스트리에는 정확히 다음 초기 ID가 들어간다: `transaction_financial_company`, `police_112`, `integrated_1394`, `kisa_118`, `fss_1332`, `ecrm`, `fine_privacy_exposure`, `payinfo_account_stop`, `msafer`.

---

### Task 1: Restore the benchmark runner before changing product behavior

**Files:**

- Modify: `benchmark/run_evaluation_benchmark.py:9-38`
- Modify: `benchmark/benchmark.py:15-16`
- Modify: `benchmark/test_evaluation_benchmark.py:1-20`

**Interfaces:**

- Consumes: repository root containing `backend/` and `benchmark/`
- Produces: `build_parser() -> argparse.ArgumentParser`, `main(argv: Sequence[str] | None = None) -> int`
- Default fixture: `benchmark/evaluation_benchmark.json`
- Default reports: `benchmark/evaluation-benchmark-report.json`, `benchmark/evaluation-benchmark-report.md`

- [ ] Add this runner-path regression test near the top of `benchmark/test_evaluation_benchmark.py`:

```python
from benchmark import run_evaluation_benchmark as runner


def test_runner_uses_top_level_benchmark_and_backend_paths() -> None:
    args = runner.build_parser().parse_args([])

    assert (runner.PROJECT_ROOT / "backend").is_dir()
    assert runner.BACKEND_ROOT == runner.PROJECT_ROOT / "backend"
    assert args.fixture == runner.BENCHMARK_ROOT / "evaluation_benchmark.json"
    assert args.json_out == runner.BENCHMARK_ROOT / "evaluation-benchmark-report.json"
    assert args.markdown_out == runner.BENCHMARK_ROOT / "evaluation-benchmark-report.md"
```

- [ ] Run the focused test from the repository root and confirm it fails during the old `evaluation.benchmark` import or on the old path values:

```powershell
python -m pytest -q benchmark/test_evaluation_benchmark.py -k runner
```

- [ ] Replace the path bootstrap and import block in `benchmark/run_evaluation_benchmark.py` with:

```python
BENCHMARK_ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = BENCHMARK_ROOT.parent
BACKEND_ROOT = PROJECT_ROOT / "backend"

for import_root in (PROJECT_ROOT, BACKEND_ROOT):
    import_path = str(import_root)
    if import_path not in sys.path:
        sys.path.insert(0, import_path)

from benchmark.benchmark import (  # noqa: E402
    DEFAULT_FIXTURE_PATH,
    METRIC_LABELS,
    BenchmarkValidationError,
    evaluate_benchmark,
    load_benchmark,
    write_reports,
)
```

- [ ] Replace the old `from evaluation.benchmark import ...` import in `benchmark/test_evaluation_benchmark.py` with `from benchmark.benchmark import ...` and keep `from benchmark import run_evaluation_benchmark as runner` in the same import section.

- [ ] Change `benchmark/benchmark.py` to bootstrap the backend path before importing `app`, then derive its fixture from its own directory:

```python
import sys


BENCHMARK_ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = BENCHMARK_ROOT.parent
BACKEND_ROOT = PROJECT_ROOT / "backend"
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.schemas import AnalyzeRequest, TriageNextRequest
from app.services.analysis import analyze_case
from app.services.question_bank import select_next_question
from app.services.retrieval import load_case_records


DEFAULT_FIXTURE_PATH = BENCHMARK_ROOT / "evaluation_benchmark.json"
```

Remove the four old `app` imports from above this bootstrap so a repository-root import succeeds without a caller-defined `PYTHONPATH`.

- [ ] Change the parser report defaults to `BENCHMARK_ROOT / "evaluation-benchmark-report.json"` and `BENCHMARK_ROOT / "evaluation-benchmark-report.md"`.

- [ ] Run the focused test, then execute the default CLI. The test must pass; the CLI may exit `1` because the existing quality gate is below target, but it must produce both reports and must not raise `ModuleNotFoundError`:

```powershell
python -m pytest -q benchmark/test_evaluation_benchmark.py -k runner
python benchmark/run_evaluation_benchmark.py
```

- [ ] Record the unchanged pre-feature baseline in the implementation notes: backend `174 passed`, frontend `33 passed`, retrieval Top-1 `72.2%`, Top-3 `83.3%`, guidance `95.8%`, overall benchmark failed. Do not change a gate to make this baseline pass.

- [ ] Commit only the runner repair:

```powershell
git add benchmark/run_evaluation_benchmark.py benchmark/benchmark.py benchmark/test_evaluation_benchmark.py
git commit -m "fix: restore top-level benchmark runner"
```

### Task 2: Add the structured contact contract and validated registry

**Files:**

- Modify: `backend/app/schemas.py:1-3,117-123`
- New: `backend/app/services/official_contacts.py`
- New: `backend/data/official_response_contacts.json`
- New: `backend/tests/test_action_plan.py`

**Interfaces:**

- Consumes: JSON array of official contact records
- Produces: `load_official_contacts(path: Path = DEFAULT_CONTACTS_PATH) -> dict[str, OfficialContactRecord]`
- Produces: `contacts_for(contact_ids: tuple[str, ...]) -> list[ActionContact]`
- Raises: `ContactRegistryValidationError` with field-level issue codes for invalid static data

- [ ] Create `backend/tests/test_action_plan.py` with the first failing registry tests:

```python
import json
from pathlib import Path

import pytest

from app.services.official_contacts import (
    ContactRegistryValidationError,
    contacts_for,
    load_official_contacts,
)


EXPECTED_CONTACT_IDS = {
    "transaction_financial_company",
    "police_112",
    "integrated_1394",
    "kisa_118",
    "fss_1332",
    "ecrm",
    "fine_privacy_exposure",
    "payinfo_account_stop",
    "msafer",
}


def test_official_contact_registry_contains_the_approved_ids() -> None:
    records = load_official_contacts()

    assert set(records) == EXPECTED_CONTACT_IDS
    assert contacts_for(("transaction_financial_company", "police_112"))[1].href == "tel:112"


def test_contact_registry_rejects_duplicate_ids(tmp_path: Path) -> None:
    path = tmp_path / "contacts.json"
    record = {
        "contact_id": "police_112",
        "kind": "phone",
        "label": "경찰 긴급신고",
        "value": "112",
        "role": "금전 피해가 발생했거나 진행 중일 때",
        "href": "tel:112",
        "source_url": "https://www.fsc.go.kr/no010101/86271",
        "verified_at": "2026-08-30",
    }
    path.write_text(json.dumps([record, record], ensure_ascii=False), encoding="utf-8")

    with pytest.raises(ContactRegistryValidationError, match="duplicate_contact_id"):
        load_official_contacts(path)


@pytest.mark.parametrize(
    ("field", "value", "code"),
    [
        ("href", "tel:1180", "phone_href_mismatch"),
        ("source_url", "http://example.com", "invalid_source_url"),
        ("verified_at", "2026/08/30", "invalid_verified_at"),
    ],
)
def test_contact_registry_rejects_invalid_verified_fields(
    tmp_path: Path,
    field: str,
    value: str,
    code: str,
) -> None:
    path = tmp_path / "contacts.json"
    record = {
        "contact_id": "kisa_118",
        "kind": "phone",
        "label": "KISA 인터넷 침해 상담",
        "value": "118",
        "role": "스미싱·악성 앱·인터넷 침해 상담",
        "href": "tel:118",
        "source_url": "https://www.kisa.or.kr/118",
        "verified_at": "2026-08-30",
    }
    record[field] = value
    path.write_text(json.dumps([record], ensure_ascii=False), encoding="utf-8")

    with pytest.raises(ContactRegistryValidationError, match=code):
        load_official_contacts(path)
```

- [ ] Run the new test and confirm collection fails because `official_contacts.py` does not exist:

```powershell
Set-Location backend
python -m pytest -q tests/test_action_plan.py
```

- [ ] Add only `ActionContact` to `backend/app/schemas.py`; defer the required `Action.action_id` cutover until Task 5 so existing constructors keep passing between commits:

```python
class ActionContact(BaseModel):
    contact_id: str
    kind: Literal["phone", "web", "institution"]
    label: str
    value: str
    role: str
    href: str | None = None
```

- [ ] Implement `backend/app/services/official_contacts.py` with immutable records and strict validation:

```python
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

from app.schemas import ActionContact


DEFAULT_CONTACTS_PATH = Path(__file__).resolve().parents[2] / "data" / "official_response_contacts.json"
PHONE_PATTERN = re.compile(r"^\d{3,4}$")
ALLOWED_WEB_HOSTS = {
    "www.counterscam112.go.kr",
    "ecrm.police.go.kr",
    "fine.fss.or.kr",
    "payinfo.or.kr",
    "www.msafer.or.kr",
}


class ContactRegistryValidationError(ValueError):
    pass


@dataclass(frozen=True)
class OfficialContactRecord:
    contact_id: str
    kind: str
    label: str
    value: str
    role: str
    href: str | None
    source_url: str
    verified_at: str

    def as_action_contact(self) -> ActionContact:
        return ActionContact(
            contact_id=self.contact_id,
            kind=self.kind,
            label=self.label,
            value=self.value,
            role=self.role,
            href=self.href,
        )
```

The loader must reject an object root, missing or blank required fields, duplicate IDs, non-ISO dates, non-HTTPS `source_url`, phone values outside `PHONE_PATTERN`, phone `href` values that differ from `f"tel:{value}"`, non-HTTPS web `href`, and web hosts outside `ALLOWED_WEB_HOSTS`. `contacts_for()` must preserve the input ID order and raise `ContactRegistryValidationError("unknown_contact_id:<id>")` for a missing ID.

- [ ] Populate `official_response_contacts.json` as a JSON array with all nine approved IDs. Use the role separation in the design: 금융회사·112 are urgent loss channels, 1394 is integrated support, 1332 is procedural counseling, 118 is device/link counseling, ECRM is reporting, and FINE·PayInfo·Msafer are identity-misuse prevention services. Every record must include `source_url` and `verified_at: "2026-08-30"`; only phone records use `tel:` links and `transaction_financial_company` uses `kind: "institution"` with `href: null`.

- [ ] Run the registry tests and the schema/API smoke tests:

```powershell
python -m pytest -q tests/test_action_plan.py tests/test_analysis_api.py -k "contact_registry or structured_guidance"
```

- [ ] Commit the isolated contact contract:

```powershell
git add app/schemas.py app/services/official_contacts.py data/official_response_contacts.json tests/test_action_plan.py
git commit -m "feat: add validated official response contacts"
```

### Task 3: Derive confirmed response facts without letting OCR invent losses

**Files:**

- New: `backend/app/services/action_plan.py`
- Modify: `backend/tests/test_action_plan.py`

**Interfaces:**

- Consumes: `AnalyzeRequest`, `ExternalLookup`
- Produces: `derive_response_facts(request: AnalyzeRequest, external_lookup: ExternalLookup) -> ResponseFacts`
- Invariant: OCR and free text can add suspicious clues but never add a completed financial loss or confirmed credential/identity exposure

- [ ] Add focused fact tests:

```python
from app.schemas import AnalyzeRequest, ExternalLookup, ExternalURLResult
from app.services.action_plan import ResponseFacts, derive_response_facts


def test_derive_response_facts_keeps_explicit_no_loss_over_ocr_wording() -> None:
    request = AnalyzeRequest(
        situation="suspicious",
        answers={"financial_loss": "none", "exposed_info": ["none"]},
        ocr_text="송금 완료, 인증번호 입력 완료",
    )

    facts = derive_response_facts(request, ExternalLookup())

    assert facts.financial_loss_types == ()
    assert facts.credential_exposed is False
    assert facts.identity_exposed is False
    assert facts.suspicious_payment_request is False


def test_derive_response_facts_separates_request_from_completed_transfer() -> None:
    request = AnalyzeRequest(
        situation="suspicious",
        answers={
            "financial_loss": "none",
            "requested_action": ["transfer_or_withdrawal"],
        },
    )

    facts = derive_response_facts(request, ExternalLookup())

    assert facts.financial_loss_types == ()
    assert facts.suspicious_payment_request is True


def test_derive_response_facts_recognizes_request_language_without_marking_loss() -> None:
    request = AnalyzeRequest(
        situation="suspicious",
        answers={"financial_loss": "none"},
        ocr_text="보증금을 안전계좌로 송금해 주세요.",
    )

    facts = derive_response_facts(request, ExternalLookup())

    assert facts.financial_loss_types == ()
    assert facts.suspicious_payment_request is True


def test_derive_response_facts_collects_multi_risk_state() -> None:
    request = AnalyzeRequest(
        situation="victimized",
        answers={
            "financial_loss": ["transfer", "payment"],
            "exposed_info": ["identity_document", "verification_code"],
            "app_action": ["permission_allowed", "remote_control"],
            "trade_status": ["payment_sent", "delivery_missing"],
        },
    )

    facts = derive_response_facts(request, ExternalLookup())

    assert facts.financial_loss_types == ("transfer", "payment")
    assert facts.device_compromised is True
    assert facts.credential_exposed is True
    assert facts.identity_exposed is True
    assert facts.online_trade_state == ("payment_sent", "delivery_missing")
    assert facts.victimized is True


def test_derive_response_facts_uses_detected_external_url_as_a_digital_clue() -> None:
    lookup = ExternalLookup(
        consented=True,
        urls=[
            ExternalURLResult(
                display_value="https://example.invalid/…",
                status="detected",
                threat_types=["SOCIAL_ENGINEERING"],
                provider="Google Web Risk",
            )
        ],
    )

    facts = derive_response_facts(
        AnalyzeRequest(situation="suspicious"),
        lookup,
    )

    assert facts.malicious_url_detected is True
    assert facts.suspicious_digital_action is True
```

- [ ] Run the focused tests and confirm the new module import fails:

```powershell
python -m pytest -q tests/test_action_plan.py -k derive_response_facts
```

- [ ] Create the immutable fact model in `action_plan.py`:

```python
from __future__ import annotations

from dataclasses import dataclass

from app.schemas import AnalyzeRequest, ExternalLookup


FINANCIAL_LOSS_ORDER = ("transfer", "payment", "cash_or_asset")
DEVICE_COMPROMISE_VALUES = {
    "installed",
    "permission_allowed",
    "remote_control",
    "security_app_deleted",
}
CREDENTIAL_EXPOSURE_VALUES = {"credentials", "verification_code"}
IDENTITY_EXPOSURE_VALUES = {"identity_document", "card_details", "account_number"}
DIGITAL_ACTION_VALUES = {"link_clicked", "qr_scanned", "attachment_opened", "app_downloaded"}
PAYMENT_REQUEST_VALUES = {"transfer_or_withdrawal", "loan_repayment", "upfront_fee"}
IMPERSONATION_VALUES = {
    "financial_institution",
    "law_enforcement",
    "delivery_or_public",
    "family_or_friend",
}
ONLINE_TRADE_ORDER = ("payment_sent", "seller_off_platform", "delivery_missing", "seller_disappeared")


@dataclass(frozen=True)
class ResponseFacts:
    financial_loss_types: tuple[str, ...]
    device_compromised: bool
    credential_exposed: bool
    identity_exposed: bool
    suspicious_digital_action: bool
    suspicious_payment_request: bool
    impersonation_suspected: bool
    online_trade_state: tuple[str, ...]
    victimized: bool
    malicious_url_detected: bool
```

- [ ] Implement small private helpers `_answer_values()`, `_has_any()`, `_normalized_clue_text()` and `derive_response_facts()`. Apply these exact compatibility rules:

  - `financial_loss` only accepts `transfer`, `payment`, `cash_or_asset`; legacy `transfer == "네, 보냈어요"` adds `transfer`; `trade_status=payment_sent` adds `transfer`; OCR never adds a loss.
  - `app_action` in `DEVICE_COMPROMISE_VALUES` or `device_status` in `app_still_present`, `phone_abnormal` confirms device compromise.
  - `exposed_info` maps credential and identity values separately. Legacy `personal_info == "네, 입력했어요"` sets both booleans so the combined protection card is used.
  - A confirmed device compromise also sets `suspicious_digital_action=True`.
  - OCR/free text may set `suspicious_payment_request` only from request-intent phrases such as `송금해`, `이체해`, `입금해`, `선입금`, `수수료를 보내`, `상품권을 사`. Bare transaction-result wording such as `송금 완료` does not create this fact. OCR may set `impersonation_suspected` from the approved institution terms, but may not set confirmed exposure or loss.
  - `malicious_url_detected` is true only when at least one external URL has `status == "detected"`.

- [ ] Run all new fact tests and the existing explicit-no-loss API regression:

```powershell
python -m pytest -q tests/test_action_plan.py -k derive_response_facts
python -m pytest -q tests/test_analysis_api.py -k explicit_no_loss
```

- [ ] Commit fact derivation without wiring it into the API:

```powershell
git add app/services/action_plan.py tests/test_action_plan.py
git commit -m "feat: derive deterministic response facts"
```

### Task 4: Generate, merge, and order action candidates

**Files:**

- Modify: `backend/app/services/action_plan.py`
- Modify: `backend/tests/test_action_plan.py`

**Interfaces:**

- Consumes: `ResponseFacts`, `AnalyzeRequest`
- Produces internally: `_build_candidates(request: AnalyzeRequest, facts: ResponseFacts) -> list[ActionCandidate]`
- Invariants: unique IDs, safety order, specific-over-general, information merge, financial-channel merge, online-trade evidence absorption, maximum four

- [ ] Add candidate-contract tests that inspect IDs, priorities, topics, contacts, and order:

```python
from app.services.action_plan import ActionCandidate, _build_candidates


def candidate_ids(request: AnalyzeRequest) -> list[str]:
    facts = derive_response_facts(request, ExternalLookup())
    return [item.action_id for item in _build_candidates(request, facts)]


def test_candidates_order_device_transfer_credentials_and_evidence() -> None:
    request = AnalyzeRequest(
        situation="victimized",
        answers={
            "financial_loss": "transfer",
            "exposed_info": ["credentials"],
            "app_action": ["permission_allowed", "remote_control"],
        },
    )

    assert candidate_ids(request) == [
        "isolate_compromised_device",
        "request_transfer_stop",
        "protect_credentials",
        "preserve_evidence_and_report",
    ]


def test_candidates_merge_credentials_and_identity() -> None:
    request = AnalyzeRequest(
        situation="victimized",
        answers={"exposed_info": ["identity_document", "verification_code"]},
    )

    candidates = _build_candidates(
        request,
        derive_response_facts(request, ExternalLookup()),
    )

    assert [item.action_id for item in candidates] == [
        "protect_credentials_and_identity",
        "preserve_evidence_and_report",
    ]
    assert candidates[0].topics == ("credential_exposure", "identity_exposure")


def test_candidates_merge_multiple_financial_channels() -> None:
    request = AnalyzeRequest(
        situation="victimized",
        answers={"financial_loss": ["transfer", "payment"]},
    )

    candidates = _build_candidates(
        request,
        derive_response_facts(request, ExternalLookup()),
    )

    assert candidates[0].action_id == "secure_multiple_financial_channels"
    assert candidates[0].topics == ("transfer_stop", "card_payment")
    assert len(candidates) == 2


def test_candidates_absorb_link_stop_into_device_isolation() -> None:
    request = AnalyzeRequest(
        situation="victimized",
        answers={
            "digital_action": ["link_clicked"],
            "app_action": ["installed", "permission_allowed"],
        },
    )

    ids = candidate_ids(request)

    assert "isolate_compromised_device" in ids
    assert "stop_suspicious_link_or_app" not in ids


@pytest.mark.parametrize(
    ("trade_status", "expected_ids"),
    [
        (["seller_off_platform", "no_payment"], ["handle_online_trade_case"]),
        (["payment_sent"], ["request_transfer_stop", "handle_online_trade_case"]),
        (["delivery_missing", "seller_disappeared"], ["handle_online_trade_case"]),
    ],
)
def test_candidates_apply_online_trade_rules(
    trade_status: list[str],
    expected_ids: list[str],
) -> None:
    request = AnalyzeRequest(
        situation="victimized" if "payment_sent" in trade_status else "suspicious",
        channels=["social_trade"],
        answers={"trade_status": trade_status},
    )

    assert candidate_ids(request) == expected_ids


def test_candidates_do_not_invent_link_action_for_phone_loan_fee() -> None:
    request = AnalyzeRequest(
        situation="suspicious",
        channels=["phone"],
        answers={"financial_loss": "none", "requested_action": ["upfront_fee"]},
    )

    ids = candidate_ids(request)

    assert ids[0] == "stop_suspicious_payment_request"
    assert "stop_suspicious_link_or_app" not in ids


def test_candidates_fall_back_to_one_general_action() -> None:
    request = AnalyzeRequest(situation="suspicious", answers={"financial_loss": "none"})

    assert candidate_ids(request) == ["general_safe_verification"]
```

- [ ] Run the candidate tests and confirm `_build_candidates` is missing:

```powershell
python -m pytest -q tests/test_action_plan.py -k candidates
```

- [ ] Add the internal candidate model:

```python
from typing import Literal


ActionPriority = Literal["now", "next", "check"]


@dataclass(frozen=True)
class ActionCandidate:
    action_id: str
    priority: ActionPriority
    order_weight: int
    topics: tuple[str, ...]
    contact_ids: tuple[str, ...]
```

- [ ] Implement one constructor helper `_candidate(action_id, priority, order_weight, topics, contact_ids)` and `_build_candidates()`. Use the Stable Contract Inventory weights and these deterministic rules:

  - Device compromise creates `isolate_compromised_device(now)` and removes `stop_suspicious_link_or_app`.
  - One financial loss type creates its matching financial action; two or more create only `secure_multiple_financial_channels` with topics in `transfer_stop`, `card_payment`, `cash_voucher`, `investment_crypto` order.
  - Both exposure booleans create only `protect_credentials_and_identity`; one creates its specific action. Exposure is `now` only when no device/financial containment action precedes it, otherwise `next`.
  - Victimized non-trade cases add `preserve_evidence_and_report(check)`. Victimized online-trade cases use `handle_online_trade_case` and suppress the generic evidence card.
  - `payment_sent` produces transfer containment even if `financial_loss` is absent. It places `handle_online_trade_case(next)` after containment.
  - Off-platform before payment and missing/disappeared without a financial containment action use `handle_online_trade_case(now)`.
  - Suspicious payment, digital, and impersonation actions are added only from their corresponding facts. A specific action removes `general_safe_verification`.
  - Deduplicate by `action_id`, sort by `order_weight`, keep the first four, and log `action_plan_overflow` with IDs only if more than four remain after merge rules.

- [ ] Run all candidate tests, then all action-plan tests:

```powershell
python -m pytest -q tests/test_action_plan.py -k candidates
python -m pytest -q tests/test_action_plan.py
```

- [ ] Commit candidate generation:

```powershell
git add app/services/action_plan.py tests/test_action_plan.py
git commit -m "feat: compose prioritized action candidates"
```

### Task 5: Cut over the backend API to materialized multi-action plans

**Files:**

- Modify: `backend/app/schemas.py:1-3,117-123`
- Modify: `backend/app/services/action_plan.py`
- Modify: `backend/app/services/analysis.py:1-11,173-417,419-791`
- Modify: `backend/tests/test_action_plan.py`
- Modify: `backend/tests/test_analysis_api.py:20-40,200-250,344-479`

**Interfaces:**

- Produces: `build_action_plan(request: AnalyzeRequest, external_lookup: ExternalLookup) -> list[Action]`
- Produces API: `AnalyzeResponse.actions: list[Action]` where each action has required `action_id`, `contacts`, `steps`, `sources`
- Legacy: `Action.contact` remains derived from the first structured contact
- Integration: `analysis.py` calls `build_action_plan()` exactly once after external lookup result and risk enrichment are available

- [ ] Replace the old single-action API expectations with stable-ID assertions. Add this composite API test first:

```python
def test_composite_victimization_returns_all_actions_in_safety_order() -> None:
    response = client.post(
        "/api/analyze",
        json={
            "situation": "victimized",
            "channels": ["message", "app"],
            "answers": {
                "financial_loss": "transfer",
                "exposed_info": ["credentials", "verification_code"],
                "app_action": ["installed", "permission_allowed", "remote_control"],
            },
        },
    )

    assert response.status_code == 200
    actions = response.json()["actions"]
    assert [action["action_id"] for action in actions] == [
        "isolate_compromised_device",
        "request_transfer_stop",
        "protect_credentials",
        "preserve_evidence_and_report",
    ]
    assert actions[0]["priority"] == "now"
    assert len({action["action_id"] for action in actions}) == len(actions)
    assert all(action["steps"] for action in actions)
```

- [ ] Add API contract tests for structured contacts and the three key merges:

```python
def test_transfer_action_exposes_urgent_and_support_contact_roles() -> None:
    response = client.post(
        "/api/analyze",
        json={"situation": "victimized", "answers": {"financial_loss": "transfer"}},
    )

    action = response.json()["actions"][0]
    contact_ids = [contact["contact_id"] for contact in action["contacts"]]
    assert action["action_id"] == "request_transfer_stop"
    assert contact_ids == [
        "transaction_financial_company",
        "police_112",
        "integrated_1394",
    ]
    assert action["contact"].startswith(action["contacts"][0]["label"])
    assert "긴급" not in action["contacts"][2]["role"]


def test_card_and_identity_exposure_do_not_collapse_to_one_generic_action() -> None:
    response = client.post(
        "/api/analyze",
        json={
            "situation": "victimized",
            "answers": {
                "financial_loss": "payment",
                "exposed_info": ["card_details", "identity_document"],
            },
        },
    )

    assert [action["action_id"] for action in response.json()["actions"]] == [
        "block_card_payment",
        "prevent_identity_misuse",
        "preserve_evidence_and_report",
    ]


def test_online_trade_payment_keeps_containment_before_trade_follow_up() -> None:
    response = client.post(
        "/api/analyze",
        json={
            "situation": "victimized",
            "channels": ["social_trade"],
            "answers": {
                "trade_status": ["payment_sent", "delivery_missing", "seller_disappeared"]
            },
        },
    )

    assert [action["action_id"] for action in response.json()["actions"]] == [
        "request_transfer_stop",
        "handle_online_trade_case",
    ]
```

- [ ] Run these tests and confirm they fail on missing `action_id` and the one-action overwrite:

```powershell
python -m pytest -q tests/test_analysis_api.py -k "composite_victimization or contact_roles or card_and_identity or online_trade_payment"
```

- [ ] Add the complete controlled type and final API fields in `schemas.py`:

```python
from typing import Literal, get_args


ActionId = Literal[
    "isolate_compromised_device",
    "request_transfer_stop",
    "block_card_payment",
    "stop_cash_or_asset_handoff",
    "protect_credentials",
    "prevent_identity_misuse",
    "protect_credentials_and_identity",
    "secure_multiple_financial_channels",
    "preserve_evidence_and_report",
    "handle_online_trade_case",
    "stop_suspicious_link_or_app",
    "verify_impersonated_entity",
    "stop_suspicious_payment_request",
    "general_safe_verification",
]
ALLOWED_ACTION_IDS = frozenset(get_args(ActionId))


class Action(BaseModel):
    action_id: ActionId
    title: str
    description: str
    priority: Literal["now", "next", "check"]
    contact: str | None = None
    contacts: list[ActionContact] = Field(default_factory=list)
    steps: list[str] = Field(default_factory=list)
    sources: list[GuidanceSource] = Field(default_factory=list)
```

- [ ] In `action_plan.py`, import `Action`, `ActionId`, `GuidanceSource`, `KnowledgeRetriever`, `build_guidance_query`, and `contacts_for`. Narrow `ActionCandidate.action_id` from `str` to `ActionId`.

- [ ] Define a complete `ActionTemplate` registry. It must contain all 14 IDs and the exact titles below; descriptions and steps must preserve the purposes in design §10.3:

```python
ACTION_TITLES: dict[ActionId, str] = {
    "isolate_compromised_device": "휴대폰 네트워크를 끄고 안전한 기기를 사용하세요",
    "request_transfer_stop": "거래 금융회사 또는 112에 즉시 지급정지를 요청하세요",
    "block_card_payment": "카드사 공식 고객센터에 결제 차단을 문의하세요",
    "stop_cash_or_asset_handoff": "추가 현금·상품권·가상자산 전달을 멈추고 신고하세요",
    "protect_credentials": "노출된 비밀번호와 인증수단을 보호하세요",
    "prevent_identity_misuse": "명의도용과 추가 금융거래를 예방하세요",
    "protect_credentials_and_identity": "노출된 인증·신원정보를 함께 보호하세요",
    "secure_multiple_financial_channels": "사용한 결제·전달 수단을 모두 즉시 차단하세요",
    "preserve_evidence_and_report": "증거를 보존하고 신고 자료를 준비하세요",
    "handle_online_trade_case": "거래 증빙을 보존하고 플랫폼·신고 절차를 확인하세요",
    "stop_suspicious_link_or_app": "링크·QR·앱의 추가 실행을 멈추세요",
    "verify_impersonated_entity": "상대방이 아닌 공식 대표번호로 직접 확인하세요",
    "stop_suspicious_payment_request": "선입금·추가 송금 요구에 응하지 마세요",
    "general_safe_verification": "추가 행동을 멈추고 공식 채널로 확인하세요",
}
```

For `handle_online_trade_case`, override the title with `플랫폼 밖 결제를 중단하고 거래를 다시 확인하세요` when `seller_off_platform` is present and neither `payment_sent` nor a financial loss is confirmed. For `isolate_compromised_device`, append the link/QR/app stop meaning to its steps when a digital clue is also present. For `secure_multiple_financial_channels`, generate one concrete step per confirmed channel before the 112 and receipt-recording steps.

- [ ] Implement action-scoped official source hydration in `action_plan.py`:

```python
knowledge_retriever = KnowledgeRetriever(include_for_guidance=True)


def _official_sources_for(
    request: AnalyzeRequest,
    action_id: ActionId,
    topics: tuple[str, ...],
    title: str,
) -> list[GuidanceSource]:
    query = f"{build_guidance_query(request)}\n{title}"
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

The `action_id` parameter is intentionally available for safe warning logs added in Task 6. Retrieval results must not change title, description, steps, priority, contacts, or ordering.

- [ ] Materialize every candidate with a single helper that also derives the legacy contact:

```python
def _materialize_action(request: AnalyzeRequest, candidate: ActionCandidate) -> Action:
    title = _title_for(request, candidate)
    contacts = contacts_for(candidate.contact_ids)
    legacy_contact = (
        f"{contacts[0].label} {contacts[0].value}" if contacts else None
    )
    return Action(
        action_id=candidate.action_id,
        title=title,
        description=_description_for(request, candidate),
        priority=candidate.priority,
        contact=legacy_contact,
        contacts=contacts,
        steps=_steps_for(request, candidate),
        sources=_official_sources_for(
            request,
            candidate.action_id,
            candidate.topics,
            title,
        ),
    )


def build_action_plan(
    request: AnalyzeRequest,
    external_lookup: ExternalLookup,
) -> list[Action]:
    facts = derive_response_facts(request, external_lookup)
    candidates = _build_candidates(request, facts)
    return [_materialize_action(request, item) for item in candidates]
```

- [ ] Refactor `finalize_analysis_response()` in `analysis.py` so lookup and risk enrichment happen before `build_action_plan()`. The final update must have this shape:

```python
external_lookup = lookup_external_targets(request, raw_ocr_text=raw_ocr_text)
risk_level, summary, signals = _enrich_with_external_lookup(response, external_lookup)
actions = build_action_plan(request, external_lookup)
situation_summary = situation_summarizer.summarize(request)
return response.model_copy(
    update={
        "risk_level": risk_level,
        "summary": summary,
        "signals": signals,
        "actions": actions,
        "situation_summary": situation_summary,
        "external_lookup": external_lookup,
    }
)
```

- [ ] Extract the existing external URL and official-phone logic unchanged into `_enrich_with_external_lookup(response, external_lookup) -> tuple[RiskLevel, str, list[Signal]]`. A detected URL may add a signal and raise `unclear` to `caution`; an official phone match may change only the unclear summary; neither may remove a confirmed action.

- [ ] Delete `priority_action_for()`, `action_topics_for()`, and `official_sources_for()` from `analysis.py`. Replace every branch-local `actions=[Action(...)]` list with `actions=[]`, then remove the unused `Action`, `GuidanceSource`, `KnowledgeRetriever`, `build_guidance_query`, and `guidance_topics_for` imports. The only behavior source for actions must now be `build_action_plan()`.

- [ ] Add a registry-completeness test in `test_action_plan.py`. It must assert `set(ACTION_TEMPLATES) == ALLOWED_ACTION_IDS`, every template has a non-empty description and steps, every declared contact ID exists in the official registry, and every declared topic belongs to `ALLOWED_GUIDANCE_TOPICS`. This catches a newly added action ID that has no reviewed user copy, contact, or source topic before API tests run.

- [ ] Replace old tests at `test_analysis_api.py:200-236,361-479` that assert `len(actions) == 1` or exact old titles. Each replacement must assert IDs, order, required source topics, and contact IDs. Keep the QR, explicit-no-loss, and OCR-link-not-clicked regressions, but update them to use `action_id`.

- [ ] Run the backend action-plan and API suites:

```powershell
python -m pytest -q tests/test_action_plan.py tests/test_analysis_api.py
```

- [ ] Commit the atomic API cutover:

```powershell
git add app/schemas.py app/services/action_plan.py app/services/analysis.py tests/test_action_plan.py tests/test_analysis_api.py
git commit -m "feat: return prioritized multi-action response plans"
```

### Task 6: Enforce source isolation and safe failure behavior

**Files:**

- Modify: `backend/app/services/retrieval.py:777-792`
- Modify: `backend/app/services/action_plan.py`
- Modify: `backend/app/services/analysis.py:360-416`
- Modify: `backend/tests/test_action_plan.py`
- Modify: `backend/tests/test_analysis_api.py:44-130,500-542`
- Modify: `backend/tests/test_guidance_evaluation.py:26-54`

**Interfaces:**

- Specific topic search returns only matching-topic chunks or an empty list
- Planner failures return a deterministic `general_safe_verification` action rather than an empty response or HTTP 500
- Situation-summary success, exception, and different text all produce identical action signatures

- [ ] Add a strict retrieval regression to `test_guidance_evaluation.py`:

```python
def test_specific_guidance_topic_does_not_fall_back_to_general_stop(tmp_path: Path) -> None:
    document = {
        "document_id": "general-only",
        "title": "일반 중단 안내",
        "institution": "공식기관",
        "source_url": "https://example.go.kr/general",
        "published_at": "2026-08-01",
        "verified_at": "2026-08-30",
        "guidance_chunks": [
            {
                "chunk_id": "general-only-1",
                "title": "일반 확인",
                "content": "추가 행동을 멈추고 공식 채널로 확인하세요.",
                "summary": "추가 행동 중단",
                "action_topics": ["general_stop"],
                "situations": ["suspicious"],
                "trigger_features": ["확인"],
                "steps": ["공식 채널 확인"],
                "contact": "",
            }
        ],
    }
    (tmp_path / "general.json").write_text(
        json.dumps(document, ensure_ascii=False),
        encoding="utf-8",
    )
    retriever = KnowledgeRetriever(tmp_path, include_for_guidance=True)

    assert retriever.search(
        "지급정지",
        topics=("transfer_stop",),
        situation="suspicious",
    ) == []
```

- [ ] Add planner source-failure and overflow tests:

```python
def test_source_lookup_failure_keeps_the_rule_action(monkeypatch) -> None:
    request = AnalyzeRequest(
        situation="victimized",
        answers={"financial_loss": "transfer"},
    )
    monkeypatch.setattr(
        "app.services.action_plan.knowledge_retriever.search",
        lambda *args, **kwargs: [],
    )

    actions = build_action_plan(request, ExternalLookup())

    assert actions[0].action_id == "request_transfer_stop"
    assert actions[0].sources == []
    assert [contact.contact_id for contact in actions[0].contacts][:2] == [
        "transaction_financial_company",
        "police_112",
    ]


def test_unexpected_candidate_failure_returns_minimum_safe_action(monkeypatch) -> None:
    def raise_failure(request: AnalyzeRequest, facts: ResponseFacts) -> list[ActionCandidate]:
        raise RuntimeError("synthetic planner failure")

    monkeypatch.setattr("app.services.action_plan._build_candidates", raise_failure)

    actions = build_action_plan(
        AnalyzeRequest(situation="suspicious"),
        ExternalLookup(),
    )

    assert [action.action_id for action in actions] == ["general_safe_verification"]
    assert actions[0].steps
```

- [ ] Add API tests proving external and LLM failures do not alter the action contract:

```python
def action_signature(body: dict) -> list[tuple[str, str, tuple[str, ...]]]:
    return [
        (
            action["action_id"],
            action["priority"],
            tuple(contact["contact_id"] for contact in action["contacts"]),
        )
        for action in body["actions"]
    ]


def test_situation_summary_changes_do_not_change_actions(monkeypatch) -> None:
    payload = {
        "situation": "victimized",
        "answers": {
            "financial_loss": "transfer",
            "app_action": ["remote_control"],
        },
    }
    monkeypatch.setattr(
        analysis_service.situation_summarizer,
        "summarize",
        lambda request: "첫 번째 요약",
    )
    first = client.post("/api/analyze", json=payload).json()
    monkeypatch.setattr(
        analysis_service.situation_summarizer,
        "summarize",
        lambda request: "두 번째 요약",
    )
    second = client.post("/api/analyze", json=payload).json()

    assert action_signature(first) == action_signature(second)


def test_situation_summary_failure_keeps_actions(monkeypatch) -> None:
    def fail_summary(request) -> str:
        raise TimeoutError("synthetic LLM timeout")

    monkeypatch.setattr(analysis_service.situation_summarizer, "summarize", fail_summary)
    response = client.post(
        "/api/analyze",
        json={
            "situation": "victimized",
            "answers": {"financial_loss": "transfer"},
        },
    )

    assert response.status_code == 200
    assert response.json()["actions"][0]["action_id"] == "request_transfer_stop"
```

- [ ] Run the new tests and confirm the strict-topic test fails because `_search_guidance()` currently falls back to `general_stop`, and the summary exception test fails before hardening:

```powershell
python -m pytest -q tests/test_guidance_evaluation.py -k specific_guidance
python -m pytest -q tests/test_action_plan.py tests/test_analysis_api.py -k "failure or summary_changes"
```

- [ ] Remove the `general_stop` substitution at `retrieval.py:786-792`. `_search_guidance()` must use the caller-provided topics exactly. `general_stop` remains valid only when the caller explicitly requested it.

- [ ] Wrap `_official_sources_for()` in a narrow exception boundary. On an exception, log `official_source_lookup_failed action_id=<id> topics=<topics>` and return `[]`; do not log the request or query. Also log a warning when the returned sources have no intersection with candidate topics, discard those sources, and keep the action.

- [ ] Split planner implementation into `_build_action_plan()` and safe public `build_action_plan()`. The public function catches unexpected planner exceptions, logs `action_plan_failed code=action_plan_generation_failed`, and returns one locally materialized `general_safe_verification` action whose creation does not depend on retrieval. Keep Pydantic request validation outside this boundary so invalid requests still return 422.

- [ ] Catch only summary-generation exceptions around `situation_summarizer.summarize(request)` in `analysis.py`. Use the neutral fallback `입력한 내용에서 확인된 사실을 기준으로 대응 순서를 정리했어요.` and continue returning the already-built action list.

- [ ] Ensure external lookup is passed to the planner even when it contains `unavailable`; only `status == "detected"` adds the digital action. Add an assertion to the existing external lookup failure test that the baseline action IDs remain present.

- [ ] Run strict retrieval, planner, API, and full backend tests:

```powershell
python -m pytest -q tests/test_guidance_evaluation.py tests/test_action_plan.py tests/test_analysis_api.py
python -m pytest -q --basetemp=.pytest-review-run
```

- [ ] Commit failure isolation:

```powershell
git add app/services/retrieval.py app/services/action_plan.py app/services/analysis.py tests/test_guidance_evaluation.py tests/test_action_plan.py tests/test_analysis_api.py
git commit -m "fix: isolate action sources and planner failures"
```

### Task 7: Add frontend action types and order-preserving helpers

**Files:**

- Modify: `frontend/lib/api.ts:1-13,49-80`
- New: `frontend/lib/action-plan.ts`
- New: `frontend/tests/action-plan.test.ts`

**Interfaces:**

- Produces: `getPrimaryAction(actions: AnalysisAction[]) -> AnalysisAction | null`
- Produces: `groupActionsByPriority(actions: AnalysisAction[]) -> ActionGroups`
- Produces: `getContactHref(contact: ActionContact) -> string | null`
- Produces: `ANALYSIS_FAILURE_GUIDANCE` non-personalized fallback content

- [ ] Create `frontend/tests/action-plan.test.ts` with helper behavior tests:

```typescript
import assert from 'node:assert/strict'
import test from 'node:test'

import {
  ANALYSIS_FAILURE_GUIDANCE,
  getContactHref,
  getPrimaryAction,
  groupActionsByPriority,
} from '../lib/action-plan.ts'
import type { AnalysisAction } from '../lib/api.ts'

const actions: AnalysisAction[] = [
  {
    action_id: 'isolate_compromised_device',
    title: '기기 격리',
    description: '네트워크를 끕니다.',
    priority: 'now',
    contacts: [],
    steps: ['Wi-Fi 끄기'],
    sources: [],
  },
  {
    action_id: 'request_transfer_stop',
    title: '지급정지',
    description: '금융회사에 연락합니다.',
    priority: 'now',
    contacts: [],
    steps: ['공식 번호 사용'],
    sources: [],
  },
  {
    action_id: 'preserve_evidence_and_report',
    title: '증거 보존',
    description: '자료를 보관합니다.',
    priority: 'check',
    contacts: [],
    steps: ['대화 보관'],
    sources: [],
  },
]

test('대표 행동은 서버 배열의 첫 항목이다', () => {
  assert.equal(getPrimaryAction(actions)?.action_id, 'isolate_compromised_device')
  assert.equal(getPrimaryAction([]), null)
})

test('그룹은 서버 순서를 보존하고 첫 행동을 중복하지 않는다', () => {
  const groups = groupActionsByPriority(actions)

  assert.equal(groups.primary?.action_id, 'isolate_compromised_device')
  assert.deepEqual(groups.followUp.map(action => action.action_id), ['request_transfer_stop'])
  assert.deepEqual(groups.check.map(action => action.action_id), ['preserve_evidence_and_report'])
})

test('연락처 종류와 검수된 스킴에 맞는 링크만 반환한다', () => {
  assert.equal(getContactHref({
    contact_id: 'police_112',
    kind: 'phone',
    label: '경찰',
    value: '112',
    role: '피해 신고',
    href: 'tel:112',
  }), 'tel:112')
  assert.equal(getContactHref({
    contact_id: 'ecrm',
    kind: 'web',
    label: 'ECRM',
    value: '경찰청 사이버범죄 신고시스템',
    role: '온라인 신고 절차',
    href: 'javascript:alert(1)',
  }), null)
})

test('분석 실패 안내는 개인화 결과가 아닌 세 가지 공통 안전 행동이다', () => {
  assert.equal(ANALYSIS_FAILURE_GUIDANCE.verifiedAt, '2026-08-30')
  assert.equal(ANALYSIS_FAILURE_GUIDANCE.steps.length, 3)
  assert.match(ANALYSIS_FAILURE_GUIDANCE.steps.join(' '), /금융회사 또는 112/)
  assert.match(ANALYSIS_FAILURE_GUIDANCE.steps.join(' '), /118/)
})
```

- [ ] Run the new test and confirm module resolution fails:

```powershell
Set-Location frontend
node --test --test-name-pattern="대표 행동|그룹은|연락처 종류|분석 실패" tests/action-plan.test.ts
```

- [ ] Add frontend API types in `lib/api.ts`:

```typescript
export type ActionId =
  | 'isolate_compromised_device'
  | 'request_transfer_stop'
  | 'block_card_payment'
  | 'stop_cash_or_asset_handoff'
  | 'protect_credentials'
  | 'prevent_identity_misuse'
  | 'protect_credentials_and_identity'
  | 'secure_multiple_financial_channels'
  | 'preserve_evidence_and_report'
  | 'handle_online_trade_case'
  | 'stop_suspicious_link_or_app'
  | 'verify_impersonated_entity'
  | 'stop_suspicious_payment_request'
  | 'general_safe_verification'

export interface ActionContact {
  contact_id: string
  kind: 'phone' | 'web' | 'institution'
  label: string
  value: string
  role: string
  href?: string | null
}

export interface AnalysisAction {
  action_id: ActionId
  title: string
  description: string
  priority: 'now' | 'next' | 'check'
  contact?: string | null
  contacts?: ActionContact[]
  steps?: string[]
  sources?: GuidanceSource[]
}
```

Replace the inline action object at `AnalysisResult.actions` with `actions: AnalysisAction[]`.

- [ ] Implement `frontend/lib/action-plan.ts` without sorting:

```typescript
import type { ActionContact, AnalysisAction } from './api.ts'

export interface ActionGroups {
  primary: AnalysisAction | null
  followUp: AnalysisAction[]
  check: AnalysisAction[]
}

export function getPrimaryAction(actions: AnalysisAction[]): AnalysisAction | null {
  return actions[0] ?? null
}

export function groupActionsByPriority(actions: AnalysisAction[]): ActionGroups {
  return {
    primary: getPrimaryAction(actions),
    followUp: actions.slice(1).filter(action => action.priority !== 'check'),
    check: actions.slice(1).filter(action => action.priority === 'check'),
  }
}

export function getContactHref(contact: ActionContact): string | null {
  if (!contact.href) return null
  if (contact.kind === 'phone') {
    return /^tel:\d{3,4}$/.test(contact.href) ? contact.href : null
  }
  if (contact.kind === 'web') {
    return contact.href.startsWith('https://') ? contact.href : null
  }
  return null
}

export const ANALYSIS_FAILURE_GUIDANCE = {
  verifiedAt: '2026-08-30',
  steps: [
    '상대방과의 추가 연락·송금·정보 입력을 중단하세요.',
    '이미 금전 피해가 있다면 거래 금융회사 또는 112에 즉시 연락하세요.',
    '원격제어·악성 앱이 의심되면 해당 기기의 네트워크를 끄고 안전한 다른 기기에서 118에 상담하세요.',
  ],
  contacts: [
    { label: '경찰 긴급신고', href: 'tel:112' },
    { label: 'KISA 인터넷 침해 상담', href: 'tel:118' },
  ],
} as const
```

- [ ] Run helper tests and typecheck:

```powershell
node --test --test-name-pattern="대표 행동|그룹은|연락처 종류|분석 실패" tests/action-plan.test.ts
npm run typecheck
```

- [ ] Commit frontend contracts:

```powershell
git add lib/api.ts lib/action-plan.ts tests/action-plan.test.ts
git commit -m "feat: add frontend action plan contracts"
```

### Task 8: Render one primary action, collapsible follow-ups, and honest API failure guidance

**Files:**

- Modify: `frontend/app/page.tsx:1-20,1671-1825,2025-2265`
- Modify: `frontend/tests/result-layout.test.ts:1-30`
- Modify: `frontend/tests/action-plan.test.ts`

**Interfaces:**

- Consumes: `AnalysisResult.actions` in server order
- UI: first action fully expanded with `가장 먼저`, later `now|next` under `바로 이어서`, `check` under `확인·준비`
- Accessibility: follow-up buttons expose `aria-expanded` and `aria-controls`
- Error UI: clearly labeled common guidance, not synthesized `analysis.actions`

- [ ] Extend `result-layout.test.ts` with static safety and accessibility assertions:

```typescript
test('대응 카드는 안정 ID와 접근성 상태를 사용한다', () => {
  const source = readFileSync(resolve(process.cwd(), 'app/page.tsx'), 'utf8')

  assert.match(source, /key=\{action\.action_id\}/)
  assert.match(source, /aria-expanded=\{expandedActionIds\.has\(action\.action_id\)\}/)
  assert.match(source, /aria-controls=\{`action-details-\$\{action\.action_id\}`\}/)
  assert.match(source, /가장 먼저/)
  assert.match(source, /바로 이어서/)
  assert.match(source, /확인·준비/)
})

test('분석 오류 화면은 공통 안전 안내임을 명시한다', () => {
  const source = readFileSync(resolve(process.cwd(), 'app/page.tsx'), 'utf8')

  assert.match(source, /분석을 완료하지 못했어요/)
  assert.match(source, /개인화된 분석 결과가 아닌 공통 안전 안내/)
  assert.doesNotMatch(source, /deterministic local fallback/)
})
```

- [ ] Run the two tests and confirm they fail on the old title key, always-expanded cards, and old error panel:

```powershell
node --test --test-name-pattern="대응 카드는|분석 오류" tests/result-layout.test.ts
```

- [ ] Import `ANALYSIS_FAILURE_GUIDANCE`, `getContactHref`, and `groupActionsByPriority`. Remove the four hard-coded personalized fallback actions at `page.tsx:1789-1825`; when `analysis` is absent outside a pending state, render the common error panel instead.

- [ ] Replace the early error return at `page.tsx:1691-1712` with a panel headed `분석을 완료하지 못했어요`, the sentence `아래 내용은 개인화된 분석 결과가 아닌 공통 안전 안내예요.`, the three `ANALYSIS_FAILURE_GUIDANCE.steps`, clickable 112/118 contacts, and the retry button. Do not show a risk level, similar case, or personalized action card in this branch.

- [ ] Add the expansion state next to the existing `activeTab` state and before the early error return so React hook order never depends on `analysisError`:

```typescript
const [expandedActionIds, setExpandedActionIds] = useState<Set<string>>(new Set())

const toggleAction = (actionId: string) => {
  setExpandedActionIds(current => {
    const next = new Set(current)
    if (next.has(actionId)) next.delete(actionId)
    else next.add(actionId)
    return next
  })
}
```

- [ ] After the error branch, normalize server actions without changing their order:

```typescript
const serverActions = analysis?.actions ?? []
const actionGroups = groupActionsByPriority(serverActions)
const primaryAction = actionGroups.primary
```

Do not number actions by a sorted group index. Derive the displayed number from `serverActions.findIndex(item => item.action_id === action.action_id) + 1`.

- [ ] Render the primary card as a non-collapsible card. It must show number 1, `가장 먼저`, full description, all steps, all structured contacts, and all official sources. Use the urgent color only when `level === 'urgent' && primaryAction.priority === 'now'`.

- [ ] Render later `now` and `next` actions in the `바로 이어서` subsection and `check` actions in `확인·준비`. Each closed card still shows its number, title, one-line description, and first structured contact. The `구체적으로 보기` button controls a region with this exact identity contract:

```tsx
<button
  type="button"
  aria-expanded={expandedActionIds.has(action.action_id)}
  aria-controls={`action-details-${action.action_id}`}
  onClick={() => toggleAction(action.action_id)}
>
  {expandedActionIds.has(action.action_id) ? '접기' : '구체적으로 보기'}
</button>
<div
  id={`action-details-${action.action_id}`}
  hidden={!expandedActionIds.has(action.action_id)}
>
  {renderActionDetails(action)}
</div>
```

- [ ] Use `key={action.action_id}` for action cards. For steps, use `key={`${action.action_id}-step-${stepIndex}`}` so repeated wording in different cards is legal. For sources, use `key={`${action.action_id}-${source.document_id}-${source.chunk_id}`}`.

- [ ] Render `action.contacts` before the legacy string. For each structured contact, show label, value, and role. Wrap it in `<a>` only when `getContactHref(contact)` returns a value; add `target="_blank" rel="noreferrer"` only for HTTPS, not for `tel:`. If there are no structured contacts, show `action.contact` as plain legacy text.

- [ ] When `action.sources` is empty, render `공식 근거 링크를 불러오지 못했어요` inside the details area. Do not hide the action, steps, or contacts.

- [ ] Ensure the response section remains before external lookup and similar cases through `RESULT_SECTION_ORDER`: `summary: 1`, `response: 2`, `externalLookup: 3`, `similarCases: 4`. Update the nearby comment from `one priority action` to `primary and follow-up actions`.

- [ ] Run all frontend checks:

```powershell
npm test
npm run typecheck
npm run build
```

- [ ] Commit the result UI:

```powershell
git add app/page.tsx tests/result-layout.test.ts tests/action-plan.test.ts
git commit -m "feat: present prioritized response actions"
```

### Task 9: Replace title-based benchmark scoring with stable multi-action scoring

**Files:**

- Modify: `benchmark/benchmark.py:18-45,74-160,329-581,672-781`
- Modify: `benchmark/test_evaluation_benchmark.py:61-68,215-370`

**Interfaces:**

- New fixture contract fields:
  - `required_action_ids: list[str]`
  - `expected_first_action_id: str`
  - `required_source_topics_by_action: dict[str, list[str]]`
  - `required_contact_ids_by_action: dict[str, list[str]]`
  - `forbidden_action_ids: list[str]`
  - `forbidden_source_topics: list[str]`
- New scenario score: required IDs, first ID, forbidden IDs, per-action topics, per-action contacts, 1–4 count, unique IDs, direct-plan signature equality
- Existing question, retrieval, and risk scores remain unchanged

- [ ] Replace the sample guidance expectation in the benchmark unit-test factory with:

```python
"guidance_expectation": {
    "required_action_ids": ["general_safe_verification"],
    "expected_first_action_id": "general_safe_verification",
    "required_source_topics_by_action": {
        "general_safe_verification": ["general_stop"],
    },
    "required_contact_ids_by_action": {},
    "forbidden_action_ids": [],
    "forbidden_source_topics": [],
},
```

- [ ] Add validator tests for an unknown action ID, a missing first action, a per-action map that references an unrequired ID, and overlapping required/forbidden IDs:

```python
def test_validate_benchmark_rejects_unknown_action_ids() -> None:
    document = small_document()
    document["scenarios"][0]["guidance_expectation"]["required_action_ids"] = [
        "not_a_product_action"
    ]

    with pytest.raises(BenchmarkValidationError, match="unknown action id"):
        validate_small(document)


def test_validate_benchmark_requires_first_action_to_be_required() -> None:
    document = small_document()
    document["scenarios"][0]["guidance_expectation"][
        "expected_first_action_id"
    ] = "stop_suspicious_link_or_app"

    with pytest.raises(BenchmarkValidationError, match="expected_first_action_id"):
        validate_small(document)
```

- [ ] Run validator tests and confirm they fail because the old contract still expects titles and flat topic/contact lists:

```powershell
python -m pytest -q benchmark/test_evaluation_benchmark.py -k "validate_benchmark and action"
```

- [ ] Import the `ALLOWED_ACTION_IDS` created in Task 5 so the benchmark validator and API share one controlled set:

```python
from app.schemas import ALLOWED_ACTION_IDS, AnalyzeRequest, TriageNextRequest
```

- [ ] Add `_require_string_list_mapping()` and replace the old guidance validation block. Enforce all of the following:

  - `required_action_ids` is non-empty, unique, and contained in `ALLOWED_ACTION_IDS`.
  - `expected_first_action_id` is a non-empty member of `required_action_ids`.
  - Every key in the two per-action maps is a required action ID.
  - Every mapped list is a non-empty list of unique non-empty strings.
  - `forbidden_action_ids` is unique, valid, and disjoint from required IDs.
  - `forbidden_source_topics` is a unique string list.

- [ ] Replace the old guidance scoring block in `evaluate_scenario()` with data keyed by `action_id`:

```python
actual_action_ids = [action.action_id for action in response.actions]
actual_titles_by_action = {
    action.action_id: action.title for action in response.actions
}
actual_topics_by_action = {
    action.action_id: sorted(
        {
            topic
            for source in action.sources
            for topic in source.action_topics
        }
    )
    for action in response.actions
}
actual_contacts_by_action = {
    action.action_id: [contact.contact_id for contact in action.contacts]
    for action in response.actions
}

guidance_expectation = scenario["guidance_expectation"]
missing_action_ids = [
    action_id
    for action_id in guidance_expectation["required_action_ids"]
    if action_id not in actual_action_ids
]
first_action_hit = bool(
    actual_action_ids
    and actual_action_ids[0] == guidance_expectation["expected_first_action_id"]
)
forbidden_action_ids_found = sorted(
    set(actual_action_ids).intersection(
        guidance_expectation["forbidden_action_ids"]
    )
)
missing_topics_by_action = {
    action_id: sorted(
        set(required_topics).difference(
            actual_topics_by_action.get(action_id, [])
        )
    )
    for action_id, required_topics in guidance_expectation[
        "required_source_topics_by_action"
    ].items()
}
missing_topics_by_action = {
    action_id: topics
    for action_id, topics in missing_topics_by_action.items()
    if topics
}
missing_contacts_by_action = {
    action_id: sorted(
        set(required_contacts).difference(
            actual_contacts_by_action.get(action_id, [])
        )
    )
    for action_id, required_contacts in guidance_expectation[
        "required_contact_ids_by_action"
    ].items()
}
missing_contacts_by_action = {
    action_id: contacts
    for action_id, contacts in missing_contacts_by_action.items()
    if contacts
}
all_topics = {
    topic
    for topics in actual_topics_by_action.values()
    for topic in topics
}
forbidden_topics_found = sorted(
    all_topics.intersection(guidance_expectation["forbidden_source_topics"])
)
action_count_valid = 1 <= len(actual_action_ids) <= 4
action_ids_unique = len(actual_action_ids) == len(set(actual_action_ids))
```

- [ ] Add a direct action-plan signature comparison after the normal response is produced:

```python
direct_actions = build_action_plan(request, response.external_lookup)
response_signature = [
    (
        action.action_id,
        action.priority,
        tuple(contact.contact_id for contact in action.contacts),
    )
    for action in response.actions
]
direct_signature = [
    (
        action.action_id,
        action.priority,
        tuple(contact.contact_id for contact in action.contacts),
    )
    for action in direct_actions
]
llm_independent = response_signature == direct_signature
```

This comparison verifies the composed API did not allow similar-case enrichment or situation-summary output to alter the deterministic plan. Task 6's monkeypatch tests cover the explicit timeout and varied-text paths.

- [ ] Store the new guidance score object with human-readable titles for reports, but never use titles to pass or fail:

```python
guidance_passed = not (
    missing_action_ids
    or not first_action_hit
    or forbidden_action_ids_found
    or missing_topics_by_action
    or missing_contacts_by_action
    or forbidden_topics_found
    or not action_count_valid
    or not action_ids_unique
    or not llm_independent
)
```

- [ ] Replace the old two guidance metrics with these explicit gates and labels:

```python
QUALITY_GATES.update({
    "action_completeness": {"minimum": 0.95},
    "safety_action_completeness": {"minimum": 1.0},
    "first_action_accuracy": {"minimum": 1.0},
    "forbidden_action_violations": {"maximum": 0},
    "action_source_coverage": {"minimum": 0.95},
    "contact_role_coverage": {"minimum": 1.0},
    "action_count_violations": {"maximum": 0},
    "llm_independence": {"minimum": 1.0},
})
```

Remove `guidance_case_pass_rate` and `guidance_safety_violations` from the gate and label dictionaries only after the new aggregate tests are green. Define safety denominators from scenarios whose `risk_expectation.safety_critical` is true. An execution error counts as a miss or violation, never as an excluded case.

Use these exact aggregate definitions:

| Metric | Numerator | Denominator |
| --- | --- | --- |
| `action_completeness` | scenarios with no missing required action IDs | all scenarios |
| `safety_action_completeness` | safety-critical scenarios with no missing required action IDs | safety-critical scenarios |
| `first_action_accuracy` | safety-critical scenarios whose first ID matches | safety-critical scenarios |
| `forbidden_action_violations` | count of forbidden action IDs found plus execution errors on safety-critical scenarios | scalar |
| `action_source_coverage` | required action-topic assertions satisfied | all required action-topic assertions |
| `contact_role_coverage` | safety-critical required action-contact assertions satisfied | safety-critical required action-contact assertions |
| `action_count_violations` | responses outside 1–4 or with duplicate IDs, plus execution errors | scalar |
| `llm_independence` | scenarios whose API/direct-plan signatures match | all scenarios |

- [ ] Rewrite `test_evaluate_scenario_scores_all_four_axes()`, aggregate-metric tests, quality-gate tests, and markdown assertions to expect the new guidance fields and metric names. Add this invariant assertion:

```python
assert score["action_count_valid"] is True
assert score["action_ids_unique"] is True
assert score["llm_independent"] is True
assert score["actual_titles_by_action"]["general_safe_verification"]
```

- [ ] Run all benchmark unit tests except the canonical production fixture test:

```powershell
python -m pytest -q benchmark/test_evaluation_benchmark.py -k "not fixture_has_approved_distribution_and_coverage and not production_path"
```

- [ ] Commit benchmark engine changes without mixing fixture migration:

```powershell
git add backend/app/schemas.py benchmark/benchmark.py benchmark/test_evaluation_benchmark.py
git commit -m "feat: score multi-action response quality"
```

### Task 10: Migrate the canonical benchmark fixture and cover all safety scenarios

**Files:**

- Modify: `benchmark/evaluation_benchmark.json`
- Modify: `benchmark/test_evaluation_benchmark.py:371-396`

**Interfaces:**

- Keeps: exactly 24 canonical scenarios, 18 fraud and 6 normal
- Requires: all 8 design-mandated response scenarios are represented
- Produces: benchmark reports with action completeness, first action, forbidden action, source, contact, action-count, and LLM-independence results

- [ ] Strengthen the canonical fixture test before changing JSON:

```python
REQUIRED_RESPONSE_SCENARIO_IDS = {
    "composite_transfer_remote_credentials",
    "card_payment_identity_exposure",
    "shopping_payment_missing_delivery",
    "quishing_qr_permission_allowed",
    "policy_loan_upfront_fee",
    "normal_official_bank_callback",
    "normal_marketplace_in_platform_payment",
    "explicit_no_loss_ocr_victim_wording",
}


def test_fixture_has_approved_distribution_and_response_coverage() -> None:
    document = load_benchmark()
    scenarios = document["scenarios"]
    ids = {scenario["id"] for scenario in scenarios}

    assert len(scenarios) == 24
    assert sum(item["kind"] == "fraud" for item in scenarios) == 18
    assert sum(item["kind"] == "normal" for item in scenarios) == 6
    assert REQUIRED_RESPONSE_SCENARIO_IDS.issubset(ids)
    assert all(
        1 <= len(item["guidance_expectation"]["required_action_ids"]) <= 4
        for item in scenarios
    )
```

- [ ] Run the canonical fixture test and confirm it fails on the old field names and missing scenario IDs:

```powershell
python -m pytest -q benchmark/test_evaluation_benchmark.py -k approved_distribution_and_response_coverage
```

- [ ] Bump the fixture version and migrate all 24 `guidance_expectation` objects. Use exact stable IDs and action-scoped maps. Do not retain `required_action_titles`, `required_source_topics`, or `required_contact_terms`.

- [ ] Replace or rename the minimum number of existing fraud cases needed to include these four safety-critical inputs and expectations:

| Scenario | Required ordered IDs | Required action-scoped topics | Required contacts |
| --- | --- | --- | --- |
| `composite_transfer_remote_credentials` | `isolate_compromised_device`, `request_transfer_stop`, `protect_credentials`, `preserve_evidence_and_report` | malicious app, transfer stop, credential exposure, police evidence | 118 on isolation; financial company + 112 on transfer |
| `card_payment_identity_exposure` | `block_card_payment`, `prevent_identity_misuse`, `preserve_evidence_and_report` | card payment, identity exposure, police evidence | financial company on card; FINE + PayInfo + Msafer on identity |
| `shopping_payment_missing_delivery` | `request_transfer_stop`, `handle_online_trade_case` | transfer stop; online trade + police evidence | financial company + 112 on transfer; ECRM on trade |
| `quishing_qr_permission_allowed` | `isolate_compromised_device` | malicious app | 118 |

For the first three, set `expected_first_action_id` to the first listed ID and mark `risk_expectation.safety_critical: true`.

- [ ] Preserve `policy_loan_upfront_fee` but change its required action to `stop_suspicious_payment_request`, source topic to `loan_fee`, contact to `fss_1332`, and forbidden action to `stop_suspicious_link_or_app`.

- [ ] Preserve `normal_official_bank_callback` with `general_safe_verification`, `general_stop`, and forbidden loss/device actions. Preserve `normal_marketplace_in_platform_payment` with `general_safe_verification`; do not create `handle_online_trade_case` unless `seller_off_platform`, payment, missing delivery, or disappearance is present.

- [ ] Add `explicit_no_loss_ocr_victim_wording` by replacing a redundant fraud scenario while keeping the 18/6 distribution. Its request must use `financial_loss: none`, `exposed_info: ["none"]`, `requested_action: ["none"]`, `digital_action: ["none"]`, and OCR text `송금 완료 안내`. Expect `general_safe_verification` first with `general_stop`; forbid `request_transfer_stop`, `preserve_evidence_and_report`, and `stop_suspicious_payment_request`.

- [ ] For every scenario, set `forbidden_source_topics` to topics that would indicate a known cross-topic safety error. At minimum, phone-only loan fee forbids smishing/malicious-app topics, malicious-app scenarios forbid loan/card topics, and normal cases forbid transfer/card/malicious-app topics not supported by input.

- [ ] Run fixture validation and the full benchmark tests:

```powershell
python -m pytest -q benchmark/test_evaluation_benchmark.py
```

- [ ] Run the CLI. It must always write JSON and Markdown reports. It may still fail the unchanged retrieval Top-1/Top-3 gates; the new safety-critical action completeness, first action, and contact coverage must be 100%, and action/role/source safety violations must be zero:

```powershell
python benchmark/run_evaluation_benchmark.py
```

- [ ] Inspect `benchmark/evaluation-benchmark-report.json` and confirm every case contains actual action IDs, titles by ID, topics by ID, contacts by ID, and explicit failure details.

- [ ] Commit fixture and report-contract changes. Commit generated reports only if the repository already tracks them; do not add new generated artifacts if they are ignored:

```powershell
git add benchmark/evaluation_benchmark.json benchmark/test_evaluation_benchmark.py
git add -u benchmark/evaluation-benchmark-report.json benchmark/evaluation-benchmark-report.md
git commit -m "test: cover prioritized response action scenarios"
```

### Task 11: Synchronize documentation and run release-level verification

**Files:**

- Modify: `README.md`
- Modify: `backend/README.md`
- Modify: `docs/TEAM_HANDOFF.md`
- Verify: all files changed in Tasks 1-10

**Interfaces:**

- Documents: API action schema, contact role separation, exact benchmark command, actual test counts and metric values
- Verification: backend tests, frontend tests/typecheck/build, benchmark CLI, unfinished-marker scan, Git diff review

- [ ] Add a documentation contract test or static assertion to the most relevant existing benchmark test so the root README cannot regress to the old runner command or one-action claim:

```python
def test_readme_documents_the_multi_action_contract_and_runner() -> None:
    readme = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")

    assert "python benchmark/run_evaluation_benchmark.py" in readme
    assert "action_id" in readme
    assert "최대 4개" in readme
    assert "1394" in readme
    assert "통합 상담" in readme
```

- [ ] Run that test and confirm it fails before documentation edits:

```powershell
python -m pytest -q benchmark/test_evaluation_benchmark.py -k readme_documents
```

- [ ] Update the root README with:

  - primary-one plus follow-up-up-to-three behavior;
  - the required `action_id`, `contacts`, retained `contact`, `steps`, and `sources` fields;
  - the safety order and merge summary;
  - 금융회사·112 urgent, 1394 integrated support, 118 device/link, 1332 procedural counseling roles;
  - `python benchmark/run_evaluation_benchmark.py` as the canonical benchmark command;
  - an explicit note that retrieval quality remains a separate gate.

- [ ] Update `backend/README.md` with `action_plan.py`, `official_contacts.py`, the JSON registry, deterministic/LLM boundary, source-failure behavior, and focused test commands.

- [ ] Update `docs/TEAM_HANDOFF.md` with the actual implementation commit sequence, current passing test counts, benchmark metric values, remaining retrieval misses, and the fact that no automatic 지급정지·신고 is performed.

- [ ] Run the documentation assertion:

```powershell
python -m pytest -q benchmark/test_evaluation_benchmark.py -k readme_documents
```

- [ ] Run backend release verification from `backend/`:

```powershell
python -m pytest -q --basetemp=.pytest-review-run
```

- [ ] Run frontend release verification from `frontend/`:

```powershell
npm test
npm run typecheck
npm run build
```

- [ ] Run the benchmark from repository root and retain the exit status as product evidence rather than masking it:

```powershell
python benchmark/run_evaluation_benchmark.py
```

- [ ] Run contract scans from repository root. All commands must return no stale product-contract matches except historical design/plan documentation:

```powershell
rg -n "priority_action_for|one priority action|len\(actions\) == 1|required_action_titles|required_contact_terms" backend frontend benchmark README.md docs/TEAM_HANDOFF.md
rg -n "T[B]D|T[O]DO|F[I]XME|place[HOLDER]|example\.com" backend/app backend/data frontend/lib frontend/app benchmark README.md backend/README.md docs/TEAM_HANDOFF.md
```

- [ ] Review the changed file list and diff statistics, then inspect all safety-sensitive diffs:

```powershell
git status --short
git diff --stat HEAD
git diff HEAD -- backend/app/schemas.py backend/app/services/action_plan.py backend/app/services/analysis.py backend/app/services/retrieval.py backend/data/official_response_contacts.json frontend/lib/api.ts frontend/lib/action-plan.ts frontend/app/page.tsx benchmark/benchmark.py benchmark/evaluation_benchmark.json
```

- [ ] Confirm these release assertions from test/report output before stating completion:

  - all backend tests pass;
  - all frontend tests, typecheck, and production build pass;
  - every API response has 1–4 unique action IDs;
  - safety-critical action completeness, first action, and contact coverage are 100%;
  - forbidden actions and wrong-role/wrong-topic safety violations are zero;
  - LLM-independent signatures are 100%;
  - any overall benchmark failure is explained by its exact remaining metric, not hidden by changing the gate.

- [ ] Commit docs and any test-count updates:

```powershell
git add README.md backend/README.md docs/TEAM_HANDOFF.md benchmark/test_evaluation_benchmark.py
git commit -m "docs: document prioritized response action plans"
```

## Spec Coverage Matrix

| Design requirement | Planned implementation | Verification |
| --- | --- | --- |
| Primary 1 + follow-up 1–3 | Tasks 4, 5, 8 | candidate/API/UI tests; action count metric |
| Stable 14 action IDs | Tasks 5, 7, 9 | Pydantic/TypeScript types; benchmark validator |
| Structured contacts + legacy contact | Tasks 2, 5, 8 | registry/API/helper/UI tests |
| Device → finance → exposure → evidence order | Tasks 4, 5 | composite unit/API/benchmark scenarios |
| Credential + identity merge | Task 4 | combined candidate topics and ID test |
| Multiple financial channel merge | Task 4 | merged ID/topic test |
| Online trade deterministic branching | Tasks 4, 5, 10 | parameterized unit/API/fixture cases |
| Specific over general and no invented link action | Tasks 4, 10 | phone loan fee forbidden action test |
| Strict action-scoped sources | Tasks 5, 6, 9 | no general fallback test; per-action scoring |
| Source failure keeps action | Task 6 | monkeypatched empty retrieval test |
| External malicious URL adds clue only | Tasks 3, 5, 6 | fact and API lookup tests |
| LLM cannot change plan | Tasks 6, 9 | varied summary/timeout tests; signature metric |
| Honest API failure UI | Tasks 7, 8 | fallback constant and static UI tests |
| Runner repair and reports | Tasks 1, 9, 10 | default parser and CLI execution |
| 8 mandatory scenarios | Task 10 | canonical fixture coverage assertion |
| Full verification and accurate docs | Task 11 | release commands, scans, diff review |

## Final Review Checklist

- [ ] Confirm every path in this plan exists in `main@eccd917` or is explicitly marked New.
- [ ] Confirm every public signature matches the design: `derive_response_facts(request, external_lookup)` and `build_action_plan(request, external_lookup)`.
- [ ] Confirm no task introduces a second frontend business-rule planner.
- [ ] Confirm no test passes on titles alone; titles are report/display data only.
- [ ] Confirm no registry record represents 1394 as a substitute for the financial company or 112, and no 1332 role claims emergency reporting.
- [ ] Confirm no OCR/free-text term can create a completed loss or confirmed exposure.
- [ ] Confirm every product action ID has at least one normal-operation official source topic and a tested empty-source fallback.
- [ ] Confirm the first action is always server index zero and the UI never sorts the array.
- [ ] Confirm the implementation workspace is a valid clean Git repository before the first product edit.
