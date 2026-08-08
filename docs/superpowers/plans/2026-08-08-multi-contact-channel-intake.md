# 금융 SOS 복수 연락 경로 입력 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 사기 의심 연락 경로를 복수 선택하고, 선택 완료 후 선택 경로에 맞는 자료 입력 화면으로 이동하도록 만든다.

**Architecture:** Next.js의 자료 입력 컴포넌트가 `selectedChannels` 배열과 첨부 파일 개수를 관리한다. FastAPI 요청 스키마는 `channels` 배열과 `attachment_count`를 추가로 받으며, 기존 `channel` 단일 값은 하위 호환을 위해 유지한다. 같은 정보 종류는 프론트에서 한 번만 렌더링한다.

**Tech Stack:** Next.js 16, React 19, TypeScript, FastAPI, Pydantic, pytest.

## Global Constraints

- 기존 금융 SOS 화면 흐름과 인라인 스타일을 유지한다.
- 사용자의 입력 부담을 줄이기 위해 경로 선택과 자료 입력을 분리한다.
- 실제 파일 업로드·OCR은 이번 작업에 포함하지 않고 파일 개수만 전달한다.
- 기존 victimized 흐름은 이체 증빙 입력 방식으로 유지한다.

---

### Task 1: FastAPI 복수 채널 요청 계약

**Files:**
- Modify: `backend/app/schemas.py`
- Modify: `backend/app/services/analysis.py`
- Test: `backend/tests/test_analysis_api.py`

**Interfaces:**
- Consumes: `channels: list[ChannelType]`, `attachment_count: int`.
- Produces: 선택된 모든 연락 경로에 대한 분석 신호.

- [ ] **Step 1: Write the failing test**

```python
def test_analyze_uses_all_selected_contact_channels() -> None:
    response = client.post(
        "/api/analyze",
        json={
            "situation": "suspicious",
            "channels": ["message", "phone"],
            "answers": {},
            "additional_info": {"phone": "010-0000-0000"},
            "attachment_count": 2,
        },
    )

    assert response.status_code == 200
    titles = {signal["title"] for signal in response.json()["signals"]}
    assert "전화로 연락을 받았어요" in titles
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest -q backend/tests/test_analysis_api.py -k all_selected_contact_channels`

Expected: FAIL because the request schema does not yet accept `channels` and the service does not iterate over an array.

- [ ] **Step 3: Write minimal implementation**

Add `channels` and `attachment_count` to `AnalyzeRequest`. Normalize the request into a list using `channels` when supplied and fall back to `[channel]` for the previous request shape. Append a channel signal for each recognized selected channel.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest -q backend/tests/test_analysis_api.py`

Expected: all API tests pass.

- [ ] **Step 5: Commit**

```bash
git add backend/app/schemas.py backend/app/services/analysis.py backend/tests/test_analysis_api.py
git commit -m "feat: support multiple intake channels"
```

### Task 2: Next.js 연락 경로 복수 선택 단계

**Files:**
- Modify: `frontend/app/page.tsx`

**Interfaces:**
- Consumes: `CONTACT_CHANNELS` and `IntakeChannel`.
- Produces: `selectedChannels: IntakeChannel[]`, `onChannelsConfirmed(channels)`.

- [ ] **Step 1: Write the failing test**

Use the existing TypeScript build as the regression test for this component because the project has no frontend test runner configured. Before implementation, record the expected compile contract:

```text
selectedChannels is an IntakeChannel[]
onChannelsConfirmed receives every selected channel in selection order
the confirmation button is disabled when selectedChannels.length === 0
```

- [ ] **Step 2: Run the existing check to establish the baseline**

Run: `npm run typecheck` from `frontend/`.

Expected: PASS before the behavior change.

- [ ] **Step 3: Write minimal implementation**

Replace the single `channel` state in the suspicious intake flow with `selectedChannels`. Toggle a card in or out of the array without resetting other cards. Render a `선택 완료` button below the cards and only reveal the upload section after confirmation. Keep victimized flow unchanged.

- [ ] **Step 4: Run the type check**

Run: `npm run typecheck` from `frontend/`.

Expected: PASS.

### Task 3: 조건부 자료 입력과 분석 요청 연결

**Files:**
- Modify: `frontend/app/page.tsx`
- Modify: `frontend/lib/api.ts`

**Interfaces:**
- Consumes: `selectedChannels` confirmed by Task 2.
- Produces: `additionalInfo`, `hasAttachment`, and `attachmentCount` in the analysis request.

- [ ] **Step 1: Write the failing test**

Add the expected request shape to the existing API contract check or manual request assertion:

```text
channels: ["message", "phone"]
has_attachment: true
attachment_count: 2
additional_info: { phone: "...", description: "..." }
```

- [ ] **Step 2: Run the check to verify the new contract is absent**

Run: `npm run typecheck` from `frontend/` and inspect the request helper signature. Expected: the current helper does not accept `channels` or `attachmentCount`.

- [ ] **Step 3: Write minimal implementation**

Allow the image input to select multiple files and store the selected file count. Build one field per information type from the union of selected channels. Update `requestAnalysis` to send `channels`, `has_attachment`, and `attachment_count`. Pass the confirmed intake data from `App` through the question flow.

- [ ] **Step 4: Run the checks**

Run: `npm run typecheck` and `npm run build` from `frontend/`.

Expected: both commands pass.

### Task 4: Full verification

**Files:**
- No new files.

- [ ] **Step 1: Run backend tests**

Run: `pytest -q backend` from the repository root.

Expected: all tests pass.

- [ ] **Step 2: Check formatting-sensitive diffs**

Run: `git diff --check`.

Expected: no whitespace errors.

- [ ] **Step 3: Review the final status**

Run: `git status --short` and confirm only the intended frontend, backend, and plan/spec files are changed.
