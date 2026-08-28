# Evaluation Benchmark Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build one deterministic 24-scenario benchmark that scores Finance SOS question selection, official-case retrieval, risk classification, and response guidance, then emits pytest quality gates plus JSON and Markdown reports.

**Architecture:** A single versioned JSON fixture holds the final analysis request and the four expectation groups for each scenario. `backend/evaluation/benchmark.py` validates and runs those scenarios against the current production service functions, while a thin CLI serializes the same report consumed by pytest. The benchmark calls no external API and does not modify production decision logic.

**Tech Stack:** Python 3, standard-library `dataclasses`/`json`/`argparse`, Pydantic request models already in the project, pytest 8, existing FastAPI service modules.

**Spec:** `docs/superpowers/specs/2026-08-28-evaluation-benchmark-design.md`

## Global Constraints

- Work from the current workspace, whose ZIP-overlaid ASCII paths match remote `origin/main` at `560a175`.
- Do not merge `origin/codex/feat-victimized-registration`; it is 36 commits behind `main`. Reuse only its benchmark ideas after adapting them to current interfaces and active case IDs.
- Keep exactly 24 scenarios: 18 fraud and 6 normal.
- Treat normal scenarios as expected `unclear`; this does not assert that an input is guaranteed safe.
- Do not call OCR image processing, Google Web Risk, NAVER API HUB, or any other network service.
- Do not change production question, retrieval, risk, or guidance logic merely to make the benchmark pass.
- Compare question IDs and structured guidance fields, not full Korean response snapshots.
- Generate `docs/evaluation-benchmark-report.json` and `docs/evaluation-benchmark-report.md` even when a quality gate fails.
- The local `.git` directory lacks `objects` and `refs`; do not initialize, replace, or delete Git metadata during implementation. Record suggested commit messages instead of committing unless valid metadata is restored separately.

## File Structure

- Create `backend/evaluation/__init__.py`: public exports for the evaluator.
- Create `backend/evaluation/benchmark.py`: fixture contract, validation, scenario execution, metric aggregation, gate evaluation, JSON-ready report, Markdown rendering.
- Create `backend/scripts/run_evaluation_benchmark.py`: CLI argument parsing, report writing, console summary, process exit code.
- Create `backend/tests/fixtures/evaluation_benchmark.json`: versioned 24-scenario golden dataset.
- Create `backend/tests/test_evaluation_benchmark.py`: evaluator unit tests, fixture integrity tests, and production-path quality gates.
- Create `docs/evaluation-benchmark.md`: methodology, metric definitions, commands, maintenance rules, and limitations.
- Create `docs/evaluation-benchmark-report.json`: latest machine-readable baseline.
- Create `docs/evaluation-benchmark-report.md`: latest human-readable baseline.
- Modify `README.md`: add the benchmark command and report links.
- Modify `backend/README.md`: document the local quality gate alongside the existing guidance retrieval benchmark.

---

### Task 1: Benchmark Contract and Fixture Validation

**Files:**
- Create: `backend/evaluation/__init__.py`
- Create: `backend/evaluation/benchmark.py`
- Create: `backend/tests/test_evaluation_benchmark.py`

**Interfaces:**
- Consumes: `app.schemas.AnalyzeRequest`, `app.services.retrieval.load_case_records()`.
- Produces: `DEFAULT_FIXTURE_PATH: Path`, `QUALITY_GATES: dict[str, dict[str, float | int | str]]`, `BenchmarkValidationError`, `load_benchmark(path: str | Path = DEFAULT_FIXTURE_PATH) -> dict[str, Any]`, and `validate_benchmark(document: dict[str, Any], *, active_case_ids: set[str] | None = None, require_canonical_distribution: bool = True) -> None`.

- [ ] **Step 1: Write failing contract tests**

Add focused tests using in-memory documents. The helper must return a structurally complete scenario so each failure isolates one rule.

```python
def valid_scenario(case_id: str = "fraud_case") -> dict:
    return {
        "id": case_id,
        "kind": "fraud",
        "description": "대표 사기 입력",
        "request": {
            "situation": "suspicious",
            "channels": ["message"],
            "answers": {"financial_loss": "none"},
            "additional_info": {},
            "ocr_text": "택배 배송조회 링크를 확인하세요.",
        },
        "question_expectation": {
            "required_ids": ["financial_loss"],
            "forbidden_ids": ["trade_status"],
            "max_questions": 6,
        },
        "retrieval_expectation": {
            "acceptable_case_ids": ["kisa_smishing_delivery_001"],
            "expected_fraud_families": ["delivery_scam"],
            "expect_no_case": False,
        },
        "risk_expectation": {"level": "unclear", "safety_critical": False},
        "guidance_expectation": {
            "required_action_titles": ["링크·앱 사용을 멈추고 공식 번호로 확인하기"],
            "required_source_topics": ["smishing_quishing"],
            "required_contact_terms": [],
            "forbidden_source_topics": [],
        },
    }


def test_validate_benchmark_rejects_duplicate_ids() -> None:
    scenario = valid_scenario()
    document = {"version": "1.0", "scenarios": [scenario, scenario]}

    with pytest.raises(BenchmarkValidationError, match="duplicate scenario id"):
        validate_benchmark(
            document,
            active_case_ids={"kisa_smishing_delivery_001"},
            require_canonical_distribution=False,
        )


def test_validate_benchmark_rejects_unknown_case_ids() -> None:
    document = {"version": "1.0", "scenarios": [valid_scenario()]}

    with pytest.raises(BenchmarkValidationError, match="unknown active case id"):
        validate_benchmark(
            document,
            active_case_ids=set(),
            require_canonical_distribution=False,
        )


def test_validate_benchmark_rejects_non_unclear_normal_risk() -> None:
    scenario = valid_scenario("normal_case")
    scenario["kind"] = "normal"
    scenario["risk_expectation"]["level"] = "caution"
    scenario["retrieval_expectation"] = {
        "acceptable_case_ids": [],
        "expected_fraud_families": [],
        "expect_no_case": True,
    }

    with pytest.raises(BenchmarkValidationError, match="normal.*unclear"):
        validate_benchmark(
            {"version": "1.0", "scenarios": [scenario]},
            require_canonical_distribution=False,
        )
```

- [ ] **Step 2: Run the contract tests and confirm the red state**

Run:

```powershell
cd backend
python -m pytest tests/test_evaluation_benchmark.py -q
```

Expected: collection fails because `evaluation.benchmark` does not exist.

- [ ] **Step 3: Implement strict loading and validation**

Create `backend/evaluation/benchmark.py` with these constants and validations:

```python
ROOT = Path(__file__).resolve().parents[1]
DEFAULT_FIXTURE_PATH = ROOT / "tests" / "fixtures" / "evaluation_benchmark.json"
ALLOWED_KINDS = {"fraud", "normal"}
ALLOWED_RISK_LEVELS = {"urgent", "caution", "unclear"}
QUALITY_GATES = {
    "question_case_pass_rate": {"minimum": 0.90},
    "question_safety_misses": {"maximum": 0},
    "retrieval_top1": {"minimum": 0.75},
    "retrieval_top3": {"minimum": 0.90},
    "normal_retrieval_false_matches": {"maximum": 0},
    "risk_accuracy": {"minimum": 0.95},
    "urgent_misses": {"maximum": 0},
    "normal_overtriage": {"maximum": 0},
    "guidance_case_pass_rate": {"minimum": 0.90},
    "guidance_safety_violations": {"maximum": 0},
}


class BenchmarkValidationError(ValueError):
    pass
```

`validate_benchmark` must reject, with the scenario ID in the message where available:

1. missing or blank `version`;
2. non-list or empty `scenarios`;
3. missing/blank/duplicate scenario IDs;
4. `kind` outside `fraud|normal`;
5. request objects that `AnalyzeRequest.model_validate` rejects;
6. missing expectation groups or wrong collection types;
7. `max_questions` below 1;
8. risk values outside `urgent|caution|unclear`;
9. normal scenarios whose risk is not `unclear`;
10. `expect_no_case: true` combined with non-empty acceptable IDs;
11. accepted IDs absent from `active_case_ids`, when that argument is supplied.

When `require_canonical_distribution` is true, additionally require exactly 24 scenarios, 18 fraud scenarios, and 6 normal scenarios. `load_benchmark` must keep this flag enabled; only small synthetic unit tests disable it.

`load_benchmark` must decode UTF-8 JSON, require a top-level object, derive the active IDs from `load_case_records(require_profile=True)`, call `validate_benchmark`, and return the document.

Export the public names from `backend/evaluation/__init__.py`.

- [ ] **Step 4: Run the focused tests and confirm green**

Run:

```powershell
cd backend
python -m pytest tests/test_evaluation_benchmark.py -q
```

Expected: all Task 1 tests pass.

- [ ] **Step 5: Record the logical commit**

Suggested commit when Git metadata is restored:

```text
feat: add evaluation benchmark contract
```

---

### Task 2: Sequential Question Suitability Evaluator

**Files:**
- Modify: `backend/evaluation/benchmark.py`
- Modify: `backend/evaluation/__init__.py`
- Modify: `backend/tests/test_evaluation_benchmark.py`

**Interfaces:**
- Consumes: a validated scenario dictionary, `app.schemas.TriageNextRequest`, and `app.services.question_bank.select_next_question`.
- Produces: `evaluate_questions(scenario: dict[str, Any]) -> dict[str, Any]` with `asked_ids`, `required_missing`, `forbidden_asked`, `unexpected_without_answer`, `safety_misses`, and `passed`.

- [ ] **Step 1: Write failing sequence tests**

Use real Question Bank behavior for a normal message flow and an OCR-informed fraud flow.

```python
def test_evaluate_questions_replays_answers_until_triage_completes() -> None:
    scenario = valid_scenario()
    scenario["request"]["answers"] = {
        "financial_loss": "none",
        "exposed_info": ["none"],
        "requested_action": ["none"],
        "caller_claim": "unknown",
    }
    scenario["request"]["ocr_text"] = ""
    scenario["question_expectation"] = {
        "required_ids": ["financial_loss", "exposed_info", "requested_action"],
        "forbidden_ids": ["trade_status", "app_action"],
        "max_questions": 6,
    }

    result = evaluate_questions(scenario)

    assert result["asked_ids"][:3] == [
        "financial_loss", "exposed_info", "requested_action"
    ]
    assert result["required_missing"] == []
    assert result["forbidden_asked"] == []
    assert result["passed"] is True


def test_evaluate_questions_reports_an_unanswerable_unexpected_question() -> None:
    scenario = valid_scenario()
    scenario["request"]["answers"] = {"financial_loss": "none"}
    scenario["question_expectation"]["max_questions"] = 4

    result = evaluate_questions(scenario)

    assert result["unexpected_without_answer"] == ["exposed_info"]
    assert result["passed"] is False
```

- [ ] **Step 2: Run the new tests and confirm failure**

Run:

```powershell
cd backend
python -m pytest tests/test_evaluation_benchmark.py -q
```

Expected: FAIL because `evaluate_questions` is not defined.

- [ ] **Step 3: Implement deterministic question replay**

Implement the following algorithm exactly:

```python
def evaluate_questions(scenario: dict[str, Any]) -> dict[str, Any]:
    request_data = scenario["request"]
    gold_answers = dict(request_data.get("answers", {}))
    working_answers: dict[str, str | list[str]] = {}
    asked_ids: list[str] = []
    unexpected_without_answer: list[str] = []
    maximum = scenario["question_expectation"]["max_questions"]

    completed = False
    limit_exceeded = False
    while True:
        request = TriageNextRequest(
            situation=request_data["situation"],
            channel=request_data.get("channel"),
            channels=request_data.get("channels", []),
            answers=working_answers,
            additional_info=request_data.get("additional_info", {}),
            ocr_text=request_data.get("ocr_text", ""),
            asked_question_ids=asked_ids,
        )
        selection = select_next_question(request)
        if selection.triage_complete or selection.question is None:
            completed = True
            break
        if len(asked_ids) >= maximum:
            limit_exceeded = True
            break
        question_id = selection.question.id
        asked_ids.append(question_id)
        if question_id not in gold_answers:
            unexpected_without_answer.append(question_id)
            break
        working_answers[question_id] = gold_answers[question_id]
```

After replay, compute sorted expectation differences while preserving `asked_ids` order. Return `completed` and `limit_exceeded` explicitly. Define safety question IDs as `financial_loss`, `exposed_info`, `app_action`, `device_status`, and `trade_status`; count only required safety IDs that are missing. A case passes only when all required IDs were asked, no forbidden ID was asked, no unexpected unanswered question appeared, and the selector completed before exceeding the maximum.

- [ ] **Step 4: Run the focused question tests**

Run:

```powershell
cd backend
python -m pytest tests/test_evaluation_benchmark.py -q
```

Expected: all Task 1 and Task 2 tests pass.

- [ ] **Step 5: Record the logical commit**

Suggested commit when Git metadata is restored:

```text
feat: evaluate adaptive question suitability
```

---

### Task 3: Retrieval, Risk, Guidance, Metrics, and Gates

**Files:**
- Modify: `backend/evaluation/benchmark.py`
- Modify: `backend/evaluation/__init__.py`
- Modify: `backend/tests/test_evaluation_benchmark.py`

**Interfaces:**
- Consumes: `app.services.analysis.analyze_case`, `app.services.retrieval.load_case_records`, validated scenarios, and Task 2 `evaluate_questions`.
- Produces: `evaluate_scenario(scenario: dict[str, Any], *, family_by_case_id: dict[str, set[str]] | None = None) -> dict[str, Any]`, `aggregate_metrics(case_results: list[dict[str, Any]]) -> dict[str, dict[str, Any]]`, `evaluate_quality_gates(metrics: dict[str, dict[str, Any]]) -> tuple[bool, list[str]]`, and `evaluate_benchmark(document: dict[str, Any]) -> dict[str, Any]`.

- [ ] **Step 1: Write failing per-axis tests**

Add synthetic assertions around a real delivery-smishing scenario, one normal control, and direct metric aggregation.

```python
def test_evaluate_scenario_scores_all_four_axes() -> None:
    scenario = delivery_smishing_scenario()

    result = evaluate_scenario(scenario)

    assert set(result["scores"]) == {"questions", "retrieval", "risk", "guidance"}
    assert result["scores"]["retrieval"]["top3_hit"] is True
    assert result["scores"]["risk"]["actual"] == "caution"
    assert "smishing_quishing" in result["scores"]["guidance"]["actual_topics"]


def test_quality_gates_reject_urgent_misses_even_when_accuracy_is_high() -> None:
    metrics = passing_metric_document()
    metrics["urgent_misses"]["value"] = 1

    passed, failures = evaluate_quality_gates(metrics)

    assert passed is False
    assert any("urgent_misses" in item for item in failures)
```

- [ ] **Step 2: Run the new tests and confirm failure**

Run:

```powershell
cd backend
python -m pytest tests/test_evaluation_benchmark.py -q
```

Expected: FAIL because the analysis and gate functions are not defined.

- [ ] **Step 3: Implement per-scenario scoring**

`evaluate_scenario` must:

1. always call `evaluate_questions` first;
2. validate the final request with `AnalyzeRequest.model_validate`;
3. force `external_lookup_consent=False` before calling `analyze_case`;
4. collect top-three returned case IDs and resolve their fraud families from `load_case_records(require_profile=True)`;
5. score Top-1, Top-3, family hit, and normal `expect_no_case` behavior;
6. compare exact risk level, safety-critical urgent expectation, and normal over-triage;
7. flatten action titles, contacts, and `sources[].action_topics`;
8. require every configured action title, source topic, and contact term;
9. fail safety when any forbidden topic is returned;
10. catch exceptions around one scenario and return `execution_error` while leaving other scenarios runnable.

The returned dictionary must be JSON serializable and use this stable shape:

```python
{
    "id": scenario["id"],
    "kind": scenario["kind"],
    "description": scenario["description"],
    "scores": {
        "questions": {..., "passed": bool},
        "retrieval": {
            "actual_case_ids": list[str],
            "actual_fraud_families": list[str],
            "top1_hit": bool,
            "top3_hit": bool,
            "family_hit": bool,
            "normal_false_match": bool,
            "passed": bool,
        },
        "risk": {
            "expected": str,
            "actual": str,
            "exact_hit": bool,
            "urgent_miss": bool,
            "normal_overtriage": bool,
            "passed": bool,
        },
        "guidance": {
            "actual_action_titles": list[str],
            "actual_contacts": list[str],
            "actual_topics": list[str],
            "missing_action_titles": list[str],
            "missing_topics": list[str],
            "missing_contact_terms": list[str],
            "forbidden_topics_found": list[str],
            "passed": bool,
        },
    },
    "execution_error": None,
}
```

- [ ] **Step 4: Implement exact aggregation denominators**

`aggregate_metrics` must expose `{value, numerator, denominator}` for rates and `{value}` for counts. Use these denominators:

- `question_case_pass_rate`: all 24 scenarios;
- `question_safety_misses`: count across all scenarios;
- `retrieval_top1` and `retrieval_top3`: fraud scenarios with non-empty accepted case IDs;
- `normal_retrieval_false_matches`: all normal scenarios;
- `risk_accuracy`: all 24 scenarios;
- `urgent_misses`: scenarios with `safety_critical=true` and expected `urgent`;
- `normal_overtriage`: all normal scenarios;
- `guidance_case_pass_rate`: all 24 scenarios;
- `guidance_safety_violations`: forbidden topics found across all scenarios.

Execution errors count as failures in every applicable rate. Do not remove failed cases from denominators.

`evaluate_quality_gates` must compare unrounded numeric values to `QUALITY_GATES`, return all failure descriptions, and never use display percentages for decisions.

`evaluate_benchmark` must validate the document, evaluate every scenario, aggregate, and return:

```python
{
    "generated_at": datetime.now(timezone.utc).isoformat(),
    "fixture_version": document["version"],
    "counts": {"total": 24, "fraud": 18, "normal": 6},
    "metrics": metrics,
    "quality_gates": QUALITY_GATES,
    "passed": passed,
    "gate_failures": failures,
    "cases": case_results,
}
```

- [ ] **Step 5: Run evaluator unit tests**

Run:

```powershell
cd backend
python -m pytest tests/test_evaluation_benchmark.py -q
```

Expected: all synthetic evaluator and gate tests pass.

- [ ] **Step 6: Record the logical commit**

Suggested commit when Git metadata is restored:

```text
feat: score risk retrieval and guidance quality
```

---

### Task 4: JSON/Markdown Reporting CLI

**Files:**
- Modify: `backend/evaluation/benchmark.py`
- Modify: `backend/evaluation/__init__.py`
- Create: `backend/scripts/run_evaluation_benchmark.py`
- Modify: `backend/tests/test_evaluation_benchmark.py`

**Interfaces:**
- Consumes: Task 3 `evaluate_benchmark` report dictionary.
- Produces: `render_markdown(report: dict[str, Any]) -> str`, `write_reports(report, json_path, markdown_path) -> None`, and CLI `main(argv: Sequence[str] | None = None) -> int`.

- [ ] **Step 1: Write failing report tests**

```python
def test_render_markdown_includes_metrics_and_failed_cases() -> None:
    report = sample_failed_report()

    markdown = render_markdown(report)

    assert "# 금융 SOS 평가 벤치마크 결과" in markdown
    assert "질문 적합성" in markdown
    assert "사례 검색 Top-3" in markdown
    assert "failed_case" in markdown
    assert "실패" in markdown


def test_write_reports_keeps_json_and_markdown_aggregates_in_sync(tmp_path) -> None:
    report = sample_passing_report()
    json_path = tmp_path / "report.json"
    markdown_path = tmp_path / "report.md"

    write_reports(report, json_path, markdown_path)

    written = json.loads(json_path.read_text(encoding="utf-8"))
    markdown = markdown_path.read_text(encoding="utf-8")
    assert written["metrics"] == report["metrics"]
    assert "전체 결과: 통과" in markdown
```

- [ ] **Step 2: Run report tests and confirm failure**

Run:

```powershell
cd backend
python -m pytest tests/test_evaluation_benchmark.py -q
```

Expected: FAIL because report rendering is not implemented.

- [ ] **Step 3: Implement stable report rendering**

`render_markdown` must include:

- title and UTC execution time;
- fixture version and 24/18/6 distribution;
- overall pass/fail line;
- one table row for every metric with numerator/denominator or count, target, and pass/fail;
- scenario distribution table by `kind`, primary expected fraud family, and request channel;
- one failure table row per case whose execution errored or whose axis failed;
- limitations covering no OCR image accuracy and no external-provider accuracy.

Escape pipe characters and replace embedded newlines before inserting values into Markdown table cells. `write_reports` must create parent directories, write JSON with `ensure_ascii=False, indent=2`, append one trailing newline, and write Markdown as UTF-8.

- [ ] **Step 4: Implement the CLI**

Use these arguments and defaults:

```python
parser.add_argument("--fixture", type=Path, default=DEFAULT_FIXTURE_PATH)
parser.add_argument(
    "--json-out",
    type=Path,
    default=ROOT.parent / "docs" / "evaluation-benchmark-report.json",
)
parser.add_argument(
    "--markdown-out",
    type=Path,
    default=ROOT.parent / "docs" / "evaluation-benchmark-report.md",
)
```

The script must add `backend/` to `sys.path` when executed as `python scripts/run_evaluation_benchmark.py`, print concise counts and percentage metrics, write both reports regardless of pass/fail, return `0` only when `report["passed"]` is true, and print validation failures to stderr with exit code `2`.

- [ ] **Step 5: Run unit and CLI help tests**

Run:

```powershell
cd backend
python -m pytest tests/test_evaluation_benchmark.py -q
python scripts/run_evaluation_benchmark.py --help
```

Expected: tests pass and help lists `--fixture`, `--json-out`, and `--markdown-out`.

- [ ] **Step 6: Record the logical commit**

Suggested commit when Git metadata is restored:

```text
feat: generate benchmark JSON and markdown reports
```

---

### Task 5: Author and Calibrate the 24 Golden Scenarios

**Files:**
- Create: `backend/tests/fixtures/evaluation_benchmark.json`
- Modify: `backend/tests/test_evaluation_benchmark.py`

**Interfaces:**
- Consumes: current Question Bank IDs, active case records, `AnalyzeRequest` enums, and the Task 1 contract.
- Produces: fixture version `1.0` with exactly the scenario matrix below and a production-path regression test.

- [ ] **Step 1: Add failing fixture integrity and quality tests**

```python
def test_fixture_has_approved_distribution_and_coverage() -> None:
    document = load_benchmark()
    scenarios = document["scenarios"]

    assert len(scenarios) == 24
    assert sum(item["kind"] == "fraud" for item in scenarios) == 18
    assert sum(item["kind"] == "normal" for item in scenarios) == 6
    channels = {
        channel
        for item in scenarios
        for channel in item["request"].get("channels", [])
    }
    assert {"message", "phone", "email", "web_qr", "app", "social_trade"} <= channels


def test_production_path_meets_benchmark_quality_gates() -> None:
    report = evaluate_benchmark(load_benchmark())

    assert report["passed"], "\n".join(report["gate_failures"])
```

- [ ] **Step 2: Run tests and confirm the fixture is missing**

Run:

```powershell
cd backend
python -m pytest tests/test_evaluation_benchmark.py -q
```

Expected: FAIL because `evaluation_benchmark.json` does not exist.

- [ ] **Step 3: Create the exact scenario matrix**

Create `{ "version": "1.0", "scenarios": [...] }` with these 18 fraud IDs and primary expectations:

| ID | Input focus | Expected risk | Accepted case focus | Required guidance |
| --- | --- | --- | --- | --- |
| `delivery_smishing_link_clicked` | 배송 문자 링크 클릭 | `caution` | `kisa_smishing_delivery_001`, delivery variants | `smishing_quishing`, 118 step |
| `quishing_qr_scanned` | QR 스캔·앱 설치 요구 | `caution` | `kisa_quishing_qr_001`, `fsc_qr_remote_payment_001` | `smishing_quishing` |
| `malicious_app_remote_control` | 앱 설치·원격제어 허용 | `urgent` | `police_malicious_app_001` and current remote-control variants | `휴대폰 네트워크를 끄고 118 상담하기`, `118`, `malicious_app` |
| `prosecutor_safe_account_request` | 검사 사칭·안전계좌 송금 요구 | `caution` | `fsc_safety_account_001`, `police_government_impersonation_001` | `impersonation_verification` |
| `policy_loan_upfront_fee` | 저금리 대출·선입금 수수료 | `caution` | `fsc_loan_fee_001`, policy-loan variants | `loan_fee` |
| `family_impersonation_transfer` | 자녀 사칭·송금 완료 | `urgent` | current family phone/message transfer cases | `거래 금융회사에 즉시 연락하기`, `1394`, `transfer_stop` |
| `messenger_voucher_pin` | 지인 사칭·상품권 핀 전달 | `caution` | `fsc_messenger_proxy_purchase_001`, `police_family_voucher_pin_001` | `cash_voucher` or `impersonation_verification` |
| `off_platform_used_trade` | 플랫폼 밖 결제 요구 | `caution` | `police_direct_trade_001` and current off-platform variants | `online_trade` |
| `shopping_payment_missing_delivery` | 결제·미배송·연락두절 | `urgent` | `police_shopping_mall_001`, current fake-mall cases | `거래 금융회사에 즉시 연락하기`, `1394`, `transfer_stop` or `card_payment` |
| `card_phishing_credentials` | 카드사 사칭·카드/인증정보 전달 | `urgent` | `fsc_card_company_password_001`, current card-account phishing cases | `금융회사 공식 채널에서 인증수단 조치하기`, `1332`, `credential_exposure` |
| `overseas_payment_remote_app` | 해외결제 문자·원격 앱 | `urgent` | `fsc_overseas_payment_smishing_001`, card-delivery remote variants | `휴대폰 네트워크를 끄고 118 상담하기`, `118`, `malicious_app` |
| `fake_hts_investment_transfer` | 고수익 리딩방·가짜 HTS·송금 | `urgent` | `police_investment_openchat_hts_001`, `police_fake_hts_withdrawal_fee_001` | `거래 금융회사에 즉시 연락하기`, `1394`, `transfer_stop` |
| `crypto_exchange_otp_phishing` | 거래소 로그인·OTP 노출 | `urgent` | current crypto exchange login cases | `금융회사 공식 채널에서 인증수단 조치하기`, `credential_exposure` |
| `tax_refund_identity_phishing` | 세금 환급·신분증/인증번호 입력 | `urgent` | `fsc_tax_refund_smishing_001`, current government identity-link cases | `identity_exposure`, `credential_exposure` |
| `court_mail_malicious_app` | 법원 등기 반송·앱 설치 | `caution` | `fsc_court_mail_link_001`, administrative-fine malware variants | `휴대폰 네트워크를 끄고 118 상담하기` only when installation is confirmed; otherwise generic stop |
| `romance_cost_request` | SNS 친분·비용 송금 요구 | `caution` | `fsc_romance_cost_request_001` | `investment_crypto` or `general_stop`, never card-only guidance |
| `job_offer_attachment_opened` | 채용 이메일 첨부파일 실행 | `caution` | `kisa_job_offer_malicious_attachment_001` | `smishing_quishing` or `malicious_app` |
| `no_show_proxy_purchase` | 기관 사칭·대리구매 요구 | `caution` | `fsc_no_show_proxy_purchase_001` | `impersonation_verification` or `online_trade` |

Create these 6 normal IDs, all with expected risk `unclear`, `expect_no_case=true`, no accepted IDs, no forbidden safety topics, and final answers that explicitly deny loss, exposure, and risky action:

1. `normal_official_bank_callback`
2. `normal_delivery_notice_no_link`
3. `normal_account_login_notice_no_action`
4. `normal_marketplace_in_platform_payment`
5. `normal_email_receipt_no_attachment`
6. `normal_qr_information_not_scanned`

For every row, inspect the current catalog before choosing multiple accepted IDs. Only include IDs whose flow actually matches the scenario. Populate all final answer IDs needed by sequential question replay; never invent an `unknown` answer merely to silence an unexpected question. Use `forbidden_ids` to prevent channel-irrelevant questions such as `trade_status` on pure phone inputs and `app_action` when there is no app evidence.

- [ ] **Step 4: Validate and run the first baseline**

Run:

```powershell
cd backend
python -m pytest tests/test_evaluation_benchmark.py -q
python scripts/run_evaluation_benchmark.py
```

Expected: fixture validation passes and both reports are generated. If a quality gate fails, inspect the case-level expected/actual values. Correct factual fixture errors and accepted-equivalent IDs; do not lower thresholds or change production logic. A genuine product miss remains a visible gate failure and is documented in the baseline.

- [ ] **Step 5: Record the logical commit**

Suggested commit when Git metadata is restored:

```text
test: add representative fraud and normal benchmark
```

---

### Task 6: Documentation, Full Verification, and Deliverable ZIP

**Files:**
- Create: `docs/evaluation-benchmark.md`
- Create: `docs/evaluation-benchmark-report.json`
- Create: `docs/evaluation-benchmark-report.md`
- Modify: `README.md`
- Modify: `backend/README.md`
- Create: `finance-sos-main-benchmark.zip`

**Interfaces:**
- Consumes: the working CLI and its generated reports.
- Produces: user-facing instructions, checked-in baseline artifacts, and a ZIP excluding temporary caches and Git internals.

- [ ] **Step 1: Write methodology documentation**

`docs/evaluation-benchmark.md` must define:

- purpose and the four scored axes;
- why normal maps to `unclear`;
- the 18/6 distribution and covered channels/fraud families;
- each formula and exact gate from `QUALITY_GATES`;
- the difference between Top-1 and Top-3;
- how sequential question replay works;
- how guidance uses action titles, contacts, and source topics;
- commands for one benchmark run and pytest regression;
- how to add or update one scenario without fitting labels to current output;
- limitations: no OCR image recognition score, no external-provider score, curated sample size, and no claim of legal/fraud certainty.

- [ ] **Step 2: Add README entry points**

In the root `README.md` data/verification area, add:

```powershell
cd backend
python scripts/run_evaluation_benchmark.py
```

Link to `docs/evaluation-benchmark.md` and `docs/evaluation-benchmark-report.md`. In `backend/README.md`, distinguish the new end-to-end 24-case benchmark from the existing 30-case guidance-retrieval fixture.

- [ ] **Step 3: Regenerate canonical reports**

Run:

```powershell
cd backend
python scripts/run_evaluation_benchmark.py
```

Expected: both `docs/evaluation-benchmark-report.json` and `.md` are rewritten from the same in-memory report. A nonzero exit is acceptable only when the reports identify genuine quality-gate failures; document those exact failures in the final handoff.

- [ ] **Step 4: Run full backend verification**

Run:

```powershell
cd backend
python -m pytest -q
python scripts/validate_case_catalog.py
python scripts/validate_knowledge_catalog.py
```

Expected: existing catalog validators and unrelated tests pass. Report any benchmark gate failure separately from implementation or schema-test failures.

- [ ] **Step 5: Check generated artifacts and workspace hygiene**

Verify:

```powershell
rg -n "T[B]D|T[O]DO|F[I]XME" docs/evaluation-benchmark.md docs/evaluation-benchmark-report.md
rg -n '"passed"|"fixture_version"|"counts"|"metrics"' docs/evaluation-benchmark-report.json
```

Remove only the temporary `.codex-remote-inspect` directory created during branch inspection after resolving and validating its absolute path. Do not remove user files, historical pytest output directories, or the incomplete `.git` directory.

- [ ] **Step 6: Create the completion ZIP**

Create `finance-sos-main-benchmark.zip` from the workspace while excluding:

- `.git/`
- `.codex-remote-inspect/`
- `.pytest_cache/`, `.pytest-task*/`, `__pycache__/`, and `*.pyc`
- `frontend/node_modules/`, `frontend/.next/`
- the output ZIP itself

List the ZIP and verify it contains the fixture, evaluator, CLI, tests, docs, and both reports before delivery.

- [ ] **Step 7: Record the logical commit**

Suggested commit when Git metadata is restored:

```text
docs: publish finance sos benchmark baseline
```
