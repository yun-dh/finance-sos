# Prioritized Response Action Plan Design

**Date:** 2026-08-30  
**Status:** Design for review  
**Approved direction:** 가장 시급한 행동 1개를 강조하고, 후속 행동 1~3개를 `지금 → 다음 → 확인·준비` 순서로 제공한다.

## 1. 기준본과 현재 상태

이 설계의 제품 코드 기준본은 사용자가 첨부한 `finance-sos.zip`의 `main@eccd917`이다. ZIP의 Git 상태는 `main...origin/main`이며 미커밋 변경이 없었다. 현재 작업 폴더의 일부 핵심 파일은 ZIP과 해시가 다르므로, 구현 전에 첨부 ZIP 기준본과 작업 폴더를 안전하게 동기화하거나 첨부 ZIP의 저장소에서 작업해야 한다. 이 문서는 설계만 추가하며 제품 코드는 변경하지 않는다.

기준본에서 확인한 현재 동작은 다음과 같다.

- `analyze_case()`의 각 분기는 피해 상황에 따라 2~3개의 행동 카드를 먼저 구성한다.
- `finalize_analysis_response()`가 최종 단계에서 기존 행동 목록을 버리고 `priority_action_for()`가 반환하는 행동 1개로 덮어쓴다.
- 송금, 인증정보 노출, 원격제어가 동시에 확인된 요청도 `거래 금융회사에 즉시 연락하기` 한 개와 `transfer_stop` 근거만 반환한다.
- 백엔드 테스트는 `len(actions) == 1`을 명시해 단일 행동 정책을 계약으로 고정한다.
- 프런트엔드는 `actions.map(...)`으로 여러 카드를 이미 렌더링할 수 있지만, 주석과 일부 표시 방식은 단일 행동을 전제로 한다.
- 현재 통합 벤치마크의 24개 시나리오는 각 시나리오에서 행동 제목 1개만 요구한다. 따라서 대응 안내 점수가 높아도 복합 피해 조치의 완전성을 증명하지 못한다.
- 첨부 ZIP의 벤치마크 실행기는 모듈 이동 후 import 경로가 맞지 않아 기본 명령이 `ModuleNotFoundError`로 실패한다. 직접 평가한 최신 기준선은 사례 검색 Top-1 72.2%, Top-3 83.3%, 대응 안내 95.8%이며 전체 기준은 실패다.

## 2. 문제 정의

현재 정책은 사용자의 인지 부담을 줄이기 위해 행동 하나만 선택하지만, 금융피해는 여러 침해가 동시에 발생할 수 있다. 예를 들어 원격제어 앱이 설치된 상태에서 송금과 인증번호 노출이 함께 일어나면 다음 조치는 서로 대체 관계가 아니다.

1. 감염 의심 기기의 네트워크를 끊고 더 사용하지 않는다.
2. 안전한 다른 기기에서 거래 금융회사 또는 112에 지급정지를 요청한다.
3. 노출된 인증수단과 계정을 보호한다.
4. 증거를 보존하고 신고·피해구제 자료를 준비한다.

현재 단일 행동 정책은 이 중 하나만 남기므로 추가 피해 방지에 필요한 조치를 누락한다. 반대로 피해가 확인되지 않은 전화 대출 권유에도 링크·앱 중단 문구를 반환하는 등, 입력에 없는 행동을 안내하는 경우가 있다.

연락처의 역할도 카드 문구와 일치하지 않는다. 금전 피해 카드의 제목과 설명은 거래 금융회사 연락을 지시하지만 화면에는 통합대응단 `1394`만 표시된다. 최신 공식 안내상 실제 금전 피해와 지급정지 요청은 거래 금융회사 또는 `112`가 우선이며, `1394`는 통합 상담·지원 창구로 구분해야 한다.

## 3. 목표

- 명시적으로 확인된 피해와 침해 상태를 모두 포함하는 행동 계획을 생성한다.
- 첫 화면에서는 가장 시급한 행동 하나를 즉시 이해할 수 있게 강조한다.
- 후속 행동은 최대 3개만 제공해 전체 행동 수를 1~4개로 제한한다.
- 행동 순서, 제목, 단계, 연락처 역할은 검수된 규칙으로 결정한다.
- 각 행동 카드의 공식 근거를 해당 행동 주제에 한정해 연결한다.
- 피해 전 의심 상황에는 실제로 존재하지 않는 링크·앱·송금 행동을 단정하지 않는다.
- API 응답과 프런트엔드 표시가 안정적인 식별자와 우선순위 계약을 공유한다.
- 복합 피해 완전성, 잘못된 행동 노출, 행동 순서, 연락처 역할을 자동 평가한다.

## 4. 비목표

- 사기 여부를 확정하거나 법률상 피해구제 대상 여부를 판정하지 않는다.
- 지급정지, 신고, 계정 차단, 앱 삭제를 서비스가 자동 실행하지 않는다.
- LLM이 행동 목록, 행동 순서, 연락처, 긴급도를 생성하거나 바꾸지 않는다.
- 모든 금융회사 대표번호를 이번 작업에서 추가하지 않는다.
- 사례 검색 Top-1·Top-3 자체를 이번 대응 방안 작업에서 개선하지 않는다. 다만 실행 가능한 평가기는 복구한다.
- OCR 엔진, 공식 사례 외부 검색, Question Bank 구조를 재설계하지 않는다.
- 별도의 사용자 계정, 사건 저장소, 백그라운드 작업 시스템을 도입하지 않는다.

## 5. 검토한 접근

### 접근 A. 단일 카드 유지, 단계만 확장

한 행동 카드 안에 모든 조치를 긴 단계 목록으로 넣는다.

- 장점: API와 화면 변경이 가장 작다.
- 단점: 송금, 기기 침해, 개인정보 노출, 신고 준비의 목적과 연락처가 한 카드에 섞인다. 행동별 공식 근거를 정확히 연결하기 어렵고, 단계가 길어져 현재 페르소나의 인지 부담을 다시 키운다.

### 접근 B. 최우선 1개 강조 + 후속 1~3개 조합 — 채택

확인된 상태별 행동 후보를 독립적으로 만들고, 안전 우선순위로 정렬·병합한 뒤 최대 4개를 반환한다. 첫 행동은 항상 펼쳐서 강조하고, 나머지는 짧게 보여준 뒤 상세 단계를 펼칠 수 있게 한다.

- 장점: 긴급성과 완전성을 동시에 확보한다. 기존 `actions` 배열과 `priority` 값을 재사용할 수 있고 행동별 출처·연락처를 분리할 수 있다.
- 단점: 행동 조합, 중복 제거, 우선순위, 복합 시나리오 평가가 필요하다.

### 접근 C. LLM 행동 계획 생성

사용자 입력과 검색 결과를 LLM에 전달해 행동 계획을 생성한다.

- 장점: 문구가 자연스럽고 다양한 상황을 표현할 수 있다.
- 단점: 긴급 순서, 연락처, 법적 절차가 비결정적으로 바뀔 수 있다. 키 미설정·장애 시 안전 동작을 보장하기 어렵고 평가 재현성이 낮다.

접근 B를 채택한다. 안전 행동은 규칙 기반으로 유지하고, 현재의 증거 한정 상황 요약 LLM은 행동 계획과 분리한다.

## 6. 핵심 제품 원칙

### 6.1 한눈에 하나, 전체로는 누락 없이

결과 화면의 첫 카드만 `가장 먼저 할 일`로 강조한다. 후속 카드가 존재해도 사용자가 첫 행동을 찾기 위해 목록을 해석하게 하지 않는다. 동시에 확인된 침해 상태에 필요한 후속 조치를 제거하지 않는다.

### 6.2 확인된 사실과 위험 요구를 구분

- `financial_loss=transfer`는 송금 완료 사실이다.
- `requested_action=transfer_or_withdrawal`은 송금 요구를 받은 사실이며 송금 완료가 아니다.
- OCR의 `송금 완료` 문구는 사용자의 명시적인 `financial_loss=none` 답변을 뒤집지 않는다.
- 앱 설치 요구와 앱 설치·권한 허용·원격제어 실행을 구분한다.
- 피해 전 의심 상황은 중단·확인 행동을 제공하되 피해가 발생했다고 표현하지 않는다.

### 6.3 카드 하나에는 목적 하나

각 카드는 `기기 격리`, `지급정지`, `인증수단 보호`, `신원도용 예방`, `증거·신고 준비`처럼 하나의 사용자 목표만 가진다. 연락처와 공식 근거도 그 목표에 직접 관련된 것만 포함한다.

### 6.4 공식기관 역할을 바꾸지 않음

- 거래 금융회사·112: 실제 금전 피해의 신속한 신고와 지급정지 요청
- 1394: 전기통신금융사기 통합 상담·지원
- 118: 스미싱·악성 앱·인터넷 침해 상담
- 1332: 금융상담과 피해구제 절차 문의
- FINE 개인정보노출자 사고예방시스템: 개인정보 노출 등록과 신규 금융거래 제한 확인
- 어카운트인포: 본인계좌 일괄지급정지와 명의 계좌 확인
- 엠세이퍼: 명의 회선 조회와 신규 개통 제한
- ECRM·경찰: 신고와 증거·피해구제 서류 절차 확인

`1394`를 거래 금융회사나 `112`의 대체 번호로 표현하지 않는다. `1332`를 진행 중 피해의 긴급 신고 번호로 표현하지 않는다.

## 7. 사용자 경험

### 7.1 결과 화면 구조

```text
[위험도와 상황 요약]

[가장 먼저 할 일]
1. 감염 의심 기기의 네트워크를 끄세요       ← 항상 펼침
   이유 / 구체적 단계 / 연락처 / 공식 근거

[바로 이어서]
2. 안전한 기기에서 금융회사·112에 연락하세요 ← 요약 + 펼치기
3. 노출된 인증수단을 보호하세요              ← 요약 + 펼치기

[확인·준비]
4. 증거를 보존하고 신고 자료를 준비하세요     ← 요약 + 펼치기
```

첫 카드는 제목, 설명, 단계, 연락처, 근거를 모두 표시한다. 두 번째 이후 카드는 제목, 한 줄 설명, 핵심 연락처를 먼저 표시하고 `구체적으로 보기`를 누르면 단계와 근거를 펼친다. JavaScript가 꺼져도 제목과 핵심 설명은 읽을 수 있어야 한다.

### 7.2 우선순위 표현

- 배열의 첫 원소가 유일한 대표 행동이다.
- `priority="now"`: 즉시 피해 확산을 막기 위한 행동
- `priority="next"`: 즉시 행동 직후 이어서 해야 하는 보호 조치
- `priority="check"`: 신고·피해구제·추가 피해 예방을 위한 확인·준비

여러 행동이 `now`여도 대표 행동은 배열의 첫 원소 하나다. 프런트엔드는 `priority`만으로 재정렬하지 않고 서버가 반환한 순서를 그대로 사용한다.

### 7.3 문구 원칙

- 명령형은 피해 방지에 필요한 짧은 행동에만 사용한다.
- `반드시 환급됩니다`, `사기입니다`, `안전합니다` 같은 확정 표현을 사용하지 않는다.
- `신청하세요`보다 `신청 가능 여부와 절차를 확인하세요`를 기본으로 하되, 공식 안내가 직접 신청을 지원하는 서비스는 정확한 범위에서만 표현한다.
- 사용자가 제공하지 않은 송금, 앱 설치, 개인정보 노출을 발생 사실로 쓰지 않는다.
- 같은 문장에 세 기관 이상을 나열하지 않는다. 기관 역할이 다르면 연락처 항목을 분리한다.

## 8. API 계약

기존 `AnalyzeResponse.actions: list[Action]`는 유지한다. 프런트엔드가 이미 배열을 처리하므로 행동 목록을 별도 응답 필드로 분리하지 않는다.

### 8.1 안정적인 행동 식별자

제목 문자열은 문구 개선과 번역에 따라 바뀔 수 있으므로 `Action`에 `action_id`를 추가한다.

```python
ActionId = Literal[...]  # 아래 통제 목록의 값만 허용


class Action(BaseModel):
    action_id: ActionId
    title: str
    description: str
    priority: Literal["now", "next", "check"]
    contact: str | None = None       # 이번 작업에서 legacy 호환 필드 유지
    contacts: list[ActionContact] = Field(default_factory=list)
    steps: list[str] = Field(default_factory=list)
    sources: list[GuidanceSource] = Field(default_factory=list)
```

초기 `action_id` 통제 목록은 다음과 같다.

| action_id | 목적 |
| --- | --- |
| `isolate_compromised_device` | 악성 앱·원격제어 의심 기기 격리 |
| `request_transfer_stop` | 송금 피해 신고와 지급정지 요청 |
| `block_card_payment` | 카드 결제 차단·이의제기 문의 |
| `stop_cash_or_asset_handoff` | 현금·상품권·가상자산 추가 전달 중단 |
| `protect_credentials` | 비밀번호·OTP·보안카드·계정 보호 |
| `prevent_identity_misuse` | 신분증·계좌정보 노출 후 명의도용 예방 |
| `protect_credentials_and_identity` | 인증정보와 신원정보가 함께 노출된 경우의 통합 보호 |
| `secure_multiple_financial_channels` | 둘 이상의 결제·전달 수단 피해를 한 번에 차단 |
| `preserve_evidence_and_report` | 증거 보존과 신고·피해구제 자료 준비 |
| `handle_online_trade_case` | 온라인 거래 증빙·플랫폼·신고 경로 확인 |
| `stop_suspicious_link_or_app` | 링크·QR·첨부·앱의 추가 실행 중단 |
| `verify_impersonated_entity` | 사칭 기관·지인을 공식 채널로 재확인 |
| `stop_suspicious_payment_request` | 대출 수수료·투자금·상품권 등 송금 요구 중단 |
| `general_safe_verification` | 특정 위험 행동이 확인되지 않은 경우의 안전 확인 |

새 행동 ID는 기존 ID로 표현할 수 없는 독립적인 사용자 목표가 있을 때만 추가한다.

### 8.2 구조화 연락처

한 카드에 역할이 다른 연락처가 필요하므로 단일 문자열 외에 `contacts`를 추가한다.

```python
class ActionContact(BaseModel):
    contact_id: str
    kind: Literal["phone", "web", "institution"]
    label: str
    value: str
    role: str
    href: str | None = None
```

예시:

```json
{
  "contact_id": "police_112",
  "kind": "phone",
  "label": "보이스피싱 피해 신고·지급정지 지원",
  "value": "112",
  "role": "금전 피해가 발생했거나 진행 중일 때",
  "href": "tel:112"
}
```

`contact`는 기존 프런트엔드와 외부 소비자를 위해 이번 작업에서 제거하지 않고 대표 연락처 표시 문자열로 유지한다. 새 프런트엔드는 `contacts`가 있으면 이를 우선 렌더링하고, 없을 때만 `contact`를 사용한다. `contact` 제거는 이 설계 범위에 포함하지 않는다.

서버는 `contacts`의 첫 항목을 `"{label} {value}"` 형식으로 직렬화해 legacy `contact`를 결정한다. 연락처가 없으면 `contact=None`이다. 프런트엔드가 임의로 대표 연락처를 고르지 않는다.

## 9. 백엔드 구조

현재 `analysis.py`는 위험도, 신호, 사례 검색, 행동 생성, 외부 조회 조합을 함께 담당하고 크기도 크다. 행동 계획을 새 모듈 `backend/app/services/action_plan.py`로 분리한다.

```text
AnalyzeRequest
  ├─ 위험도·신호·유사 사례 계산                analysis.py
  ├─ 외부 URL·전화 보조 조회                   external_lookup.py
  ├─ 확인 사실 파생                            action_plan.py
  ├─ 행동 후보 생성                            action_plan.py
  ├─ 후보 병합·정렬·상한 적용                  action_plan.py
  ├─ 행동별 공식 근거·연락처 연결              action_plan.py + retrieval.py
  └─ 최종 AnalyzeResponse 조합                 analysis.py
```

### 9.1 내부 모델

```python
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


@dataclass(frozen=True)
class ActionCandidate:
    action_id: str
    priority: Literal["now", "next", "check"]
    order_weight: int
    topics: tuple[str, ...]
    contact_ids: tuple[str, ...]
```

`ResponseFacts`는 사용자의 명시적 답변을 최우선으로 사용한다. OCR과 자유 입력은 위험 요구나 보조 단서를 추가할 수 있지만, 명시적 부정 답변을 피해 발생으로 바꾸지 않는다.

### 9.2 공개 함수

```python
def derive_response_facts(
    request: AnalyzeRequest,
    external_lookup: ExternalLookup,
) -> ResponseFacts:
    ...


def build_action_plan(
    request: AnalyzeRequest,
    external_lookup: ExternalLookup,
) -> list[Action]:
    ...
```

`analysis.py`는 `build_action_plan()`만 호출하며 행동별 조건을 중복하지 않는다. 기존 `priority_action_for()`와 각 분석 분기의 죽은 행동 구성 코드는 제거한다.

### 9.3 최종 조합 순서

1. 요청에서 위험도·신호·유사 사례를 계산한다.
2. 동의 범위 안에서 외부 조회를 수행한다.
3. 외부 위험 URL이 있으면 위험도와 신호를 현재 규칙대로 보강한다.
4. 요청과 외부 조회 결과로 `build_action_plan()`을 호출한다.
5. 증거 한정 상황 요약을 생성한다.
6. 행동 계획, 상황 요약, 외부 조회를 한 번에 `AnalyzeResponse`에 반영한다.

외부 위험 URL이 탐지되면 `stop_suspicious_link_or_app` 후보를 추가한다. 이후 중복 제거 규칙을 적용한다. 공식 번호 일치나 URL 미탐지는 기존 피해 행동을 제거하거나 위험도를 낮추지 못한다.

## 10. 행동 생성 매트릭스

| 확인 상태 | 생성 행동 | 우선순위 | 공식 대응 주제 | 기본 연락처 |
| --- | --- | --- | --- | --- |
| 원격제어·권한 허용·기기 이상·의심 앱 잔존 | `isolate_compromised_device` | `now` | `malicious_app` | 118, 1394 지원 |
| 송금 완료 | `request_transfer_stop` | `now` | `transfer_stop` | 거래 금융회사, 112, 1394 지원 |
| 카드 결제 완료·카드정보 관련 결제 피해 | `block_card_payment` | `now` | `card_payment` | 카드사 공식 고객센터, 112 |
| 현금·상품권·가상자산 전달 | `stop_cash_or_asset_handoff` | `now` | 상황에 따라 `cash_voucher`, `investment_crypto`, `police_evidence` | 112, 1394 지원 |
| 비밀번호·로그인정보·OTP·보안카드·인증번호 노출 | `protect_credentials` | 앞선 기기·금전 행동이 없으면 `now`, 있으면 `next` | `credential_exposure` | 거래 금융회사, 1332 상담 |
| 신분증·계좌번호·카드정보 등 신원정보 노출 | `prevent_identity_misuse` | 앞선 기기·금전 행동이 없으면 `now`, 있으면 `next` | `identity_exposure` | FINE, 어카운트인포, 엠세이퍼 |
| 피해 상황이며 증거·신고 준비가 필요 | `preserve_evidence_and_report` | `check` | `police_evidence` | 112, ECRM |
| 온라인 거래에서 플랫폼 밖 결제·송금·미배송·연락두절 | `handle_online_trade_case` | 아래 10.1절의 결정 규칙 | `online_trade`, 피해 시 `police_evidence` | 플랫폼 신고, 112/ECRM 또는 1372 경로 |
| 링크 클릭·QR 스캔·첨부 실행·앱 다운로드 또는 위험 URL 탐지 | `stop_suspicious_link_or_app` | `now` | `smishing_quishing`, 필요 시 `malicious_app` | 118 |
| 기관·수사기관·금융회사·지인 사칭 의심 | `verify_impersonated_entity` | 별도 중단 행동이 없으면 `now`, 있으면 `next` | `impersonation_verification` | 해당 기관 공식 대표번호 |
| 대출 선입금·투자금·상품권·추가 송금 요구, 아직 미지급 | `stop_suspicious_payment_request` | `now` | `loan_fee`, `investment_crypto`, `cash_voucher` 중 실제 단서 | 1332 또는 1394 상담 |
| 위 조건이 없고 정보가 부족 | `general_safe_verification` | `now` | `general_stop` | 공식기관 직접 확인 |

### 10.1 온라인 거래 분기

- `seller_off_platform`이고 결제 전이면 `handle_online_trade_case`를 `now`로 두고 플랫폼 밖 결제를 중단한 뒤 플랫폼 내 결제·안전결제 여부를 확인한다.
- `payment_sent`는 송금 완료 단서로도 취급해 `request_transfer_stop`을 `now`, `handle_online_trade_case`를 `next`로 둔다.
- `delivery_missing` 또는 `seller_disappeared`만 확인되고 별도의 금전 차단 행동이 없으면 `handle_online_trade_case`를 `now`로 둔다. 금전 차단 행동이 있으면 `next`로 둔다.
- 피해 온라인 거래의 `handle_online_trade_case`는 증거 보존, 플랫폼 신고, 경찰·소비자 경로 구분을 포함하고 별도 `preserve_evidence_and_report` 카드를 생성하지 않는다.
- 단순 상품 하자·환불 분쟁과 범죄 의심을 구분한다. 범죄 피해를 확정하지 않으며 1372·소비자24 경로와 경찰 신고 경로를 같은 의미로 표현하지 않는다.
- 결제·송금 완료가 함께 확인되면 `request_transfer_stop` 또는 `block_card_payment`를 `handle_online_trade_case`보다 먼저 둔다.

### 10.2 정보 노출 병합

`credential_exposed`와 `identity_exposed`가 모두 참이면 하나의 `노출된 인증·신원정보 보호하기` 카드로 반드시 병합한다. 병합된 카드는 `protect_credentials_and_identity`를 사용하고 `credential_exposure`, `identity_exposure` 두 주제와 두 종류의 후속 단계를 모두 요구한다. 둘 중 하나만 참이면 각각 `protect_credentials` 또는 `prevent_identity_misuse`를 사용한다.

### 10.3 행동 템플릿 계약

아래 제목과 단계는 최초 구현의 검수 기준이다. 표현을 다듬을 수 있지만 단계의 의미와 연락처 역할을 제거하거나 다른 행동에 섞지 않는다.

#### `isolate_compromised_device`

- 제목: `휴대폰 네트워크를 끄고 안전한 기기를 사용하세요`
- 단계: 모바일 데이터와 Wi-Fi 끄기 → 의심 앱·금융앱을 더 실행하지 않기 → 다른 안전한 기기에서 118에 점검 절차 문의
- 연락처: `kisa_118` 우선, `integrated_1394` 지원
- 출처 주제: `malicious_app`

#### `request_transfer_stop`

- 제목: `거래 금융회사 또는 112에 즉시 지급정지를 요청하세요`
- 단계: 문자·상대방이 준 번호가 아닌 금융회사 공식 번호 또는 112 이용 → 이체 시각·금액·상대 계좌 준비 → 접수번호와 후속 서류 안내 기록
- 연락처: `transaction_financial_company`, `police_112`, `integrated_1394` 지원
- 출처 주제: `transfer_stop`

#### `block_card_payment`

- 제목: `카드사 공식 고객센터에 결제 차단을 문의하세요`
- 단계: 카드 뒷면·공식 앱의 번호 이용 → 최근 승인내역과 모르는 결제 확인 → 이용정지·재발급·이의제기 가능 절차 문의
- 연락처: `transaction_financial_company`, 실제 범죄 피해 시 `police_112`
- 출처 주제: `card_payment`

#### `stop_cash_or_asset_handoff`

- 제목: `추가 현금·상품권·가상자산 전달을 멈추고 신고하세요`
- 단계: 추가 전달·핀번호 공유 중단 → 상대방·전달 수단·지갑·상품권 기록 보존 → 112에 피해 사실과 후속 절차 문의
- 연락처: `police_112`, `integrated_1394` 지원
- 출처 주제: 현금은 `police_evidence`, 상품권은 `cash_voucher`, 투자·가상자산은 `investment_crypto`

#### `secure_multiple_financial_channels`

- 제목: `사용한 결제·전달 수단을 모두 즉시 차단하세요`
- 단계: 확인된 은행·카드·거래소별 공식 채널 연락 → 112 피해 신고 → 수단별 접수번호와 조치 결과 기록
- 연락처: `transaction_financial_company`, `police_112`, `integrated_1394` 지원
- 출처 주제: 확인된 수단에 해당하는 `transfer_stop`, `card_payment`, `cash_voucher`, `investment_crypto`의 합집합

#### `protect_credentials`

- 제목: `노출된 비밀번호와 인증수단을 보호하세요`
- 단계: 안전한 기기에서 공식 앱·사이트 직접 접속 → 비밀번호 변경과 OTP·보안카드·인증수단 정지·재발급 문의 → 같은 비밀번호를 쓴 금융·이메일 계정 함께 변경
- 연락처: `transaction_financial_company`, 절차 상담은 `fss_1332`
- 출처 주제: `credential_exposure`

#### `prevent_identity_misuse`

- 제목: `명의도용과 추가 금융거래를 예방하세요`
- 단계: FINE 개인정보 노출 등록 확인 → 어카운트인포에서 본인 명의 계좌와 일괄지급정지 필요 여부 확인 → 신분증·휴대전화 명의도용 우려가 있으면 엠세이퍼 회선 조회·가입 제한 확인
- 연락처: `fine_privacy_exposure`, `payinfo_account_stop`, `msafer`
- 출처 주제: `identity_exposure`

#### `protect_credentials_and_identity`

- 제목: `노출된 인증·신원정보를 함께 보호하세요`
- 단계: `protect_credentials`의 인증수단 조치 → FINE 개인정보 노출 등록 → 어카운트인포·엠세이퍼에서 추가 명의도용 여부와 예방 조치 확인
- 연락처: `transaction_financial_company`, `fine_privacy_exposure`, `payinfo_account_stop`, `msafer`
- 출처 주제: `credential_exposure`, `identity_exposure`

#### `preserve_evidence_and_report`

- 제목: `증거를 보존하고 신고 자료를 준비하세요`
- 단계: 대화·통화기록·URL·상대 정보·거래내역을 삭제하지 않기 → 피해 시각과 요구·행동을 시간순으로 정리 → 경찰·금융회사가 안내한 신고·피해구제 서류 확인
- 연락처: `police_112`, `ecrm`
- 출처 주제: `police_evidence`

#### `handle_online_trade_case`

- 결제 전 제목: `플랫폼 밖 결제를 중단하고 거래를 다시 확인하세요`
- 피해 의심 제목: `거래 증빙을 보존하고 플랫폼·신고 절차를 확인하세요`
- 단계: 게시글·프로필·대화·결제·배송 기록 보존 → 플랫폼 신고 → 범죄 의심은 112/ECRM, 일반 소비자 분쟁은 1372·소비자24 경로 확인
- 연락처: 상태에 따라 플랫폼 공식 신고, `police_112`, `ecrm`; 일반 분쟁은 검수된 소비자 상담 경로
- 출처 주제: `online_trade`, 피해 상황은 `police_evidence`

#### `stop_suspicious_link_or_app`

- 제목: `링크·QR·앱의 추가 실행을 멈추세요`
- 단계: 링크·QR·첨부·앱을 더 열지 않기 → 추가 입력·권한 허용·화면공유 중단 → 118 또는 보호나라의 공식 경로로 상담·제보
- 연락처: `kisa_118`
- 출처 주제: `smishing_quishing`, 앱 실행·설치 단서는 `malicious_app` 추가

#### `verify_impersonated_entity`

- 제목: `상대방이 아닌 공식 대표번호로 직접 확인하세요`
- 단계: 메시지·통화 속 번호 사용 중단 → 기관 공식 홈페이지를 직접 열어 대표번호 확인 → 사실 확인 전 송금·정보 제공 중단
- 연락처: 해당 기관의 검수된 공식 대표번호; 금융 상담은 `fss_1332`
- 출처 주제: `impersonation_verification`

#### `stop_suspicious_payment_request`

- 제목: `선입금·추가 송금 요구에 응하지 마세요`
- 단계: 수수료·보증금·투자금·상품권 요구 중단 → 상대가 보낸 결제 경로 사용 중단 → 금융회사·금융상담·통합대응 창구에서 사실 확인
- 연락처: 대출·투자 단서는 `fss_1332`, 상품권·일반 피싱 단서는 `integrated_1394`
- 출처 주제: 실제 단서에 따라 `loan_fee`, `investment_crypto`, `cash_voucher`

#### `general_safe_verification`

- 제목: `추가 행동을 멈추고 공식 채널로 확인하세요`
- 단계: 추가 송금·정보 입력·앱 설치를 하지 않기 → 상대가 제공한 연락처 대신 공식 홈페이지 직접 이용 → 근거가 부족하다는 점을 유지하고 필요 시 공식 상담
- 연락처: 확인 대상 기관의 공식 대표번호 또는 `integrated_1394`
- 출처 주제: `general_stop`

## 11. 정렬·병합·상한 규칙

### 11.1 안전 우선순위

다음 순서를 고정한다.

1. 진행 중인 기기 통제 차단: 원격제어·악성 앱 의심 기기 네트워크 격리
2. 금전 확산 차단: 송금 지급정지, 카드 차단, 추가 현금·자산 전달 중단
3. 인증·신원정보 보호
4. 증거 보존, 신고, 피해구제 준비
5. 피해 전 의심 상황의 공식 채널 재확인

기기 침해와 송금 피해가 함께 있으면 `기기 네트워크 끊기`를 첫 행동으로 두고, `안전한 다른 기기에서 금융회사·112 연락`을 두 번째로 둔다. 이 결합 순서는 개별 공식 조치를 사용자에게 안전하게 연결하기 위한 제품 규칙이며, 특정 기관이 모든 복합 상황에 대해 공표한 단일 순서라고 표현하지 않는다.

### 11.2 중복 제거

- 특정 행동이 있으면 `general_safe_verification`을 제거한다.
- `stop_suspicious_link_or_app`와 `isolate_compromised_device`가 함께 있으면 기기 격리 카드가 링크·앱 추가 실행 중단 단계를 포함하고 전자를 제거한다.
- 온라인 거래 송금 피해가 있으면 지급정지는 독립 카드로 유지하고, 온라인 거래 카드에서는 지급정지 단계를 반복하지 않는다.
- `protect_credentials`와 `prevent_identity_misuse`는 노출 정보가 각각 존재할 때만 생성하고, 둘 다 존재하면 10.2절의 병합 규칙을 사용한다.
- `financial_loss`에 둘 이상의 결제·전달 수단이 들어오면 개별 금융 행동을 `secure_multiple_financial_channels` 하나로 병합한다. 이 카드는 확인된 수단별 차단 단계를 모두 포함하고 관련 주제를 합친다.
- 피해 온라인 거래의 `handle_online_trade_case`는 증거·신고 준비를 포함하므로 `preserve_evidence_and_report`를 제거한다.
- 같은 `action_id`는 한 번만 반환한다.

### 11.3 행동 수 상한

- 최소 1개, 최대 4개를 반환한다.
- 상한을 넘으면 일반 확인 행동을 먼저 제거하고, 의미가 겹치는 정보 노출 행동을 병합한다.
- 다중 금융수단, 정보 노출, 온라인 거래·증거 카드에 10.1·10.2·11.2절의 병합을 적용하면 현재 입력 계약에서 후보가 4개를 넘지 않는다.
- 병합 후에도 4개를 넘는 것은 구현 불변식 위반이다. 서버는 고정 안전 순서의 첫 4개를 반환하고 `action_plan_overflow` 오류 코드와 행동 ID만 기록한다. 사용자 원문·OCR·민감정보는 로그에 포함하지 않으며, 이 경로는 테스트 실패로 취급한다.

## 12. 공식 연락처 레지스트리

연락처 문자열을 행동 함수마다 하드코딩하지 않는다. `backend/data/official_response_contacts.json`을 추가해 다음 필드를 관리한다.

```json
{
  "contact_id": "integrated_1394",
  "kind": "phone",
  "label": "전기통신금융사기 통합대응단",
  "value": "1394",
  "role": "전기통신금융사기 통합 상담·지원",
  "href": "tel:1394",
  "source_url": "https://www.counterscam112.go.kr/board/CONTENT_000000000015.do",
  "verified_at": "2026-08-30"
}
```

초기 레지스트리는 `transaction_financial_company`, `police_112`, `integrated_1394`, `kisa_118`, `fss_1332`, `ecrm`, `fine_privacy_exposure`, `payinfo_account_stop`, `msafer`를 포함한다.

검증기는 다음을 보장한다.

- `contact_id` 고유성
- 전화 `value`는 검수된 숫자·대표번호 형식
- 전화 `href`는 같은 값의 `tel:` 링크
- 웹 링크는 HTTPS이며 검수된 정확한 공식 호스트
- `role`, `source_url`, `verified_at` 필수
- 카드에 연결된 모든 `contact_id`가 레지스트리에 존재

공식 역할 검수 기준:

- [금융위원회 2026 피해 대응 안내](https://www.fsc.go.kr/no010101/86271)
- [경찰청 ECRM 피해구제 절차](https://ecrm.police.go.kr/minwon/crs/quick/vichelp)
- [전기통신금융사기 통합대응단 역할](https://www.counterscam112.go.kr/board/CONTENT_000000000015.do)
- [어카운트인포 본인계좌 일괄지급정지 안내](https://payinfo.or.kr/cs/faq/qryListWebFaq.do?t=094528)

## 13. 공식 근거 연결

행동 문구는 검수된 템플릿으로 고정하고, `KnowledgeRetriever`는 그 행동을 뒷받침하는 출처를 연결한다. 검색 결과가 행동 내용을 생성하지 않으며 행동 순서를 바꾸지 않는다.

### 13.1 주제 제한

각 행동 후보는 허용 `topics`를 명시한다. `official_sources_for()`는 해당 주제 후보만 검색한다.

- 지급정지 카드에 `smishing_quishing`만 있는 출처를 연결하지 않는다.
- 악성 앱 카드에 `transfer_stop`만 있는 출처를 연결하지 않는다.
- 대출 선입금 카드의 제목·단계가 링크·앱 중단으로 바뀌지 않는다.
- `general_stop`은 특정 주제 후보가 전혀 없을 때만 사용한다.

### 13.2 출처 실패 처리

공식 근거 검색이 비어도 안전 행동 자체를 제거하지 않는다. 대신:

- 검수된 규칙 행동과 구조화 연락처는 그대로 표시한다.
- `sources=[]`를 허용한다.
- 프런트엔드는 출처 영역을 숨기고 행동 카드에 `공식 근거 링크를 불러오지 못했어요` 같은 짧은 상태를 표시한다.
- 서버는 행동 ID와 주제만 경고로 기록하고 사용자 입력·OCR 원문은 기록하지 않는다.

정상 운영 기준에서는 모든 제품 행동 ID가 최소 한 개 이상의 공식 문서 청크로 연결되어야 한다. 출처 없는 행동은 테스트·벤치마크에서 실패다.

## 14. LLM 경계

현재 LLM 기능은 증거 한정 상황 요약과 검증된 사건 프로필 보완에만 사용한다.

- LLM 입력 전에 민감정보를 마스킹한다.
- LLM 프로필 제안은 현재 허용값과 원문 증거 검증을 통과한 보조 특징만 추가한다.
- LLM은 `ResponseFacts.financial_loss_types`, `device_compromised`, `credential_exposed`, `identity_exposed`를 참으로 만들 수 없다. 이 값들은 사용자 명시 답변과 검수된 규칙만 사용한다.
- LLM 출력은 `action_id`, `priority`, `contacts`, `steps`, `sources`를 생성·삭제·재정렬하지 못한다.
- 키 미설정, 타임아웃, 파싱 실패 시 동일한 규칙 기반 행동 계획을 반환한다.

## 15. 프런트엔드 설계

### 15.1 타입과 변환

`frontend/lib/api.ts`에 `ActionContact`와 `action_id`, `contacts`를 추가한다. `contact`는 호환 필드로 유지한다.

`frontend/lib/action-plan.ts`를 추가해 다음 표시 전용 함수를 둔다.

```typescript
groupActionsByPriority(actions)
getPrimaryAction(actions)
getContactHref(contact)
```

프런트엔드는 서버 행동을 재분류하거나 재정렬하지 않는다. 그룹 함수는 반환 순서를 유지하면서 화면 섹션만 나눈다.

### 15.2 렌더링

- 첫 카드에 `가장 먼저` 배지와 강한 테두리를 사용한다.
- `urgent` 위험도이면서 첫 카드가 `now`일 때만 긴급 강조색을 사용한다.
- 후속 카드에는 `바로 이어서` 또는 `확인·준비` 레이블을 표시한다.
- 전화 연락처는 `tel:` 링크와 역할 설명을 함께 표시한다.
- 기관명만 있는 연락처는 클릭 가능한 번호를 임의 생성하지 않는다.
- 웹 연락처는 검수된 공식 URL만 새 창으로 연다.
- 동일 번호라도 역할이 다르면 레이블을 생략하지 않는다.
- 후속 상세 열기 버튼은 `aria-expanded`, `aria-controls`를 제공한다.
- 행동 카드의 React key는 제목이 아니라 `action_id`를 사용한다.

### 15.3 API 실패 시 최소 안전 안내

전체 백엔드 행동 계획을 TypeScript로 복제하지 않는다. 규칙 이중화는 장기적으로 순서와 연락처 불일치를 만든다.

API 오류·타임아웃 화면에는 개인화 결과로 보이지 않는 고정 `분석을 완료하지 못했어요` 패널과 다음 최소 안내만 제공한다.

1. 상대방과의 추가 연락·송금·정보 입력을 중단한다.
2. 이미 금전 피해가 있다면 거래 금융회사 또는 112에 즉시 연락한다.
3. 원격제어·악성 앱이 의심되면 해당 기기의 네트워크를 끄고 안전한 다른 기기에서 118에 상담한다.

이 패널은 `analysis.actions`처럼 표시하지 않고, 공식 분석 결과가 아니라 공통 안전 안내임을 명시한다. 공식 링크는 프런트엔드에 검수된 최소 연락처 상수로 두고 검증일을 주석과 테스트로 관리한다.

## 16. 오류 처리와 안전성

- 행동 계획 생성은 외부 네트워크를 요구하지 않는다.
- 행동 계획 생성 중 예상하지 못한 예외가 나면 최소 규칙 행동 1개와 공통 안전 안내를 서버 응답으로 반환하고 500 응답으로 결과 화면을 비우지 않는다.
- 단, 요청 스키마 오류는 기존처럼 422로 반환한다.
- 외부 조회 실패는 `external_lookup` 상태에 표시하고 행동 계획 생성 실패로 전파하지 않는다.
- 공식 출처 검색 실패는 13.2절의 출처 없는 행동 처리로 격리한다.
- 연락처·출처 URL은 서버의 검증된 데이터만 렌더링하며 사용자 입력으로 URL을 만들지 않는다.
- 로그에는 `action_id`, 우선순위, 대응 주제, 오류 코드만 남기고 전화번호·계좌번호·OCR·설명 원문을 남기지 않는다.

## 17. 평가 설계

현재 제목 기반 단일 행동 평가는 안정 ID 기반 다중 행동 평가로 교체한다.

### 17.1 fixture 계약

```json
{
  "guidance_expectation": {
    "required_action_ids": [
      "isolate_compromised_device",
      "request_transfer_stop",
      "protect_credentials",
      "preserve_evidence_and_report"
    ],
    "expected_first_action_id": "isolate_compromised_device",
    "required_source_topics_by_action": {
      "isolate_compromised_device": ["malicious_app"],
      "request_transfer_stop": ["transfer_stop"],
      "protect_credentials": ["credential_exposure"],
      "preserve_evidence_and_report": ["police_evidence"]
    },
    "required_contact_ids_by_action": {
      "isolate_compromised_device": ["kisa_118"],
      "request_transfer_stop": ["police_112", "transaction_financial_company"]
    },
    "forbidden_action_ids": [],
    "forbidden_source_topics": []
  }
}
```

문구 변경을 허용하기 위해 제목은 합격 판정에 사용하지 않는다. 보고서에는 사람이 읽을 수 있도록 실제 제목을 함께 기록한다.

### 17.2 필수 복합 시나리오

- 송금 + 원격제어 + 인증정보 노출
- 카드 결제 + 카드정보·신분증 노출
- 온라인 거래 송금 + 미배송 + 판매자 연락두절
- QR 스캔 + 앱 권한 허용, 금전 피해 없음
- 대출 선입금 요구, 링크·앱 단서 없음, 미송금
- 정상 금융회사 콜백, 위험 행동 없음
- 정상 플랫폼 내 결제, 미배송·연락두절 없음
- 명시적 피해 부정 + OCR에 피해 문구 존재

### 17.3 지표와 합격 기준

| 지표 | 정의 | 합격 기준 |
| --- | --- | --- |
| 행동 완전성 | 필수 `action_id`가 모두 존재하는 시나리오 비율 | 전체 95% 이상, 안전 중요 복합 시나리오 100% |
| 첫 행동 정확도 | `expected_first_action_id` 일치율 | 안전 중요 시나리오 100% |
| 불필요 행동 | 금지 `action_id` 또는 입력에 없는 피해 단정 | 0건 |
| 행동별 근거 | 각 행동의 필수 source topic 충족 | 전체 95% 이상, 잘못된 안전 주제 0건 |
| 연락처 역할 | 행동별 필수 contact ID 충족 | 안전 중요 시나리오 100%, 잘못된 역할 0건 |
| 행동 수 | 기본 응답 1~4개, 중복 ID 없음 | 위반 0건 |
| LLM 독립성 | 키 없음·실패 시 행동 계획 동일 | 100% |

기존 질문, 사례 검색, 위험도 지표는 유지한다. 대응 안내 점수만 높고 사례 검색이 기준 미달인 경우 전체 결과는 계속 실패로 보고한다.

### 17.4 실행기 복구

평가를 신뢰하려면 첨부 ZIP의 깨진 실행기를 먼저 복구한다. 현재의 최상위 `benchmark/` 배치를 유지하되 다음 경로를 일치시킨다.

- 실행기 import: `benchmark.benchmark`
- 제품 import 경로: 저장소의 `backend/`를 `sys.path`에 추가
- 기본 fixture: `benchmark/evaluation_benchmark.json`
- 기본 보고서: `benchmark/evaluation-benchmark-report.json`, `benchmark/evaluation-benchmark-report.md`
- README 실행 명령: `python benchmark/run_evaluation_benchmark.py`

이 복구는 평가 실행 가능성을 위한 선행 작업이며 제품 행동을 바꾸지 않는다.

## 18. 테스트 전략

### 18.1 백엔드 단위 테스트

새 `backend/tests/test_action_plan.py`에서 다음을 검증한다.

- `derive_response_facts()`가 명시적 피해와 요구를 구분함
- 명시적 부정 답변을 OCR이 뒤집지 않음
- 상태별 후보 생성
- 복합 피해 정렬 순서
- 특정 행동이 있을 때 일반 행동 제거
- 링크 중단과 기기 격리 병합
- 정보 노출 병합
- 최대 4개 상한과 `now` 보존
- 행동별 주제·연락처 ID
- LLM 설정과 무관한 결정성
- 검색 결과가 없어도 행동은 유지됨

### 18.2 API 계약 테스트

`backend/tests/test_analysis_api.py`의 `len(actions) == 1` 테스트를 삭제하고 다음 계약으로 교체한다.

- 단일 피해는 필요한 행동과 후속 신고 준비를 반환
- 복합 피해는 모든 필수 행동을 정해진 순서로 반환
- 각 행동에 고유 `action_id`, 유효 `priority`, 단계, 연락처, 정확한 주제의 출처가 존재
- 전화 대출 선입금 사례에 링크·앱 행동이 나타나지 않음
- 정상·정보 부족 사례가 피해 발생을 단정하지 않음
- 외부 위험 URL이 링크 중단 행동을 보강함
- 외부 조회 실패가 행동을 제거하지 않음

### 18.3 프런트엔드 테스트

- 첫 행동이 항상 펼쳐지고 `가장 먼저`로 표시됨
- 서버 배열 순서가 유지됨
- `now`, `next`, `check` 섹션 레이블
- 후속 상세 펼치기의 접근성 속성
- `contacts` 우선, legacy `contact` fallback
- `tel:`·HTTPS 링크만 클릭 가능
- API 실패 시 개인화 결과가 아닌 공통 안전 안내 표시
- React key가 `action_id`
- 결과 섹션 순서에서 대응 방안이 외부 조회·유사 사례보다 앞섬

### 18.4 전체 검증

```powershell
cd backend
python -m pytest -q

cd ../frontend
npm test
npm run typecheck
npm run build

cd ..
python benchmark/run_evaluation_benchmark.py
```

Windows에서 pytest 기본 임시 폴더 권한 문제가 있으면 저장소 내부의 무시된 경로를 `--basetemp`로 명시한다. 환경 오류와 코드 실패를 같은 것으로 보고하지 않는다.

## 19. 파일 변경 범위

### 새 파일

- `backend/app/services/action_plan.py`
- `backend/data/official_response_contacts.json`
- `backend/tests/test_action_plan.py`
- `frontend/lib/action-plan.ts`

### 수정 파일

- `backend/app/schemas.py`
- `backend/app/services/analysis.py`
- `backend/app/services/retrieval.py`
- `backend/app/services/knowledge_catalog.py` 또는 연락처 전용 validator
- `backend/tests/test_analysis_api.py`
- `backend/tests/test_guidance_evaluation.py`
- `frontend/lib/api.ts`
- `frontend/app/page.tsx`
- `frontend/tests/result-layout.test.ts`
- `benchmark/benchmark.py`
- `benchmark/evaluation_benchmark.json`
- `benchmark/test_evaluation_benchmark.py`
- `benchmark/run_evaluation_benchmark.py`
- `README.md`
- `backend/README.md`
- `docs/TEAM_HANDOFF.md`

Question Bank, OCR 구현, 사례 카탈로그, 외부 공식 사례 검색 코드는 새 테스트가 결함을 드러내지 않는 한 수정하지 않는다.

## 20. 구현 순서와 마이그레이션

1. 첨부 ZIP `main@eccd917`과 구현 작업 폴더의 기준을 일치시킨다.
2. 현재 백엔드·프런트 테스트와 직접 벤치마크 기준선을 기록한다.
3. 깨진 벤치마크 import·기본 경로만 복구해 같은 기준선을 재현한다.
4. `ActionContact`, `action_id`, 연락처 레지스트리 validator의 실패 테스트를 작성한다.
5. `ResponseFacts`와 행동 후보·정렬·병합 단위 테스트를 먼저 작성한다.
6. `action_plan.py`를 구현하고 기존 단일 행동 덮어쓰기를 제거한다.
7. API 복합 피해 계약 테스트를 추가하고 행동별 출처를 연결한다.
8. 프런트 타입과 우선순위 UI를 구현한다.
9. 벤치마크 fixture와 지표를 다중 행동 계약으로 확장한다.
10. 전체 테스트, typecheck, build, 벤치마크를 실행한다.
11. README와 TEAM_HANDOFF를 실제 구현·명령·수치에 맞게 갱신한다.

데이터베이스 마이그레이션은 없다. API에는 필드가 추가되지만 기존 `actions` 배열과 `contact`를 이번 작업에서 유지하므로 기존 소비자는 계속 읽을 수 있다. 기능 플래그는 추가하지 않는다.

## 21. 완료 조건

다음 조건을 모두 충족해야 대응 방안 보완을 완료로 본다.

- 복합 피해에서 확인된 기기·금전·정보·신고 조치가 누락되지 않는다.
- 첫 행동은 항상 하나이며 정해진 안전 우선순위와 일치한다.
- 전체 행동은 1~4개이고 중복 `action_id`가 없다.
- 피해 전 의심 요청에 입력에 없는 피해 행동을 단정하지 않는다.
- 전화 대출 선입금 사례에 링크·앱 중단 문구가 나타나지 않는다.
- 금전 피해 카드에 거래 금융회사·112가 긴급 역할로 표시되고, 1394는 통합 지원 역할로 구분된다.
- 인증정보와 신원정보 노출 조치가 구분되거나 명시적인 병합 카드로 제공된다.
- 각 제품 행동은 검수된 공식 출처 주제를 최소 하나 이상 가진다.
- LLM 키 없음·오류·잘못된 응답에서도 행동 목록과 순서가 변하지 않는다.
- API 실패 화면은 개인화 결과로 오인되지 않는 공통 안전 안내를 제공한다.
- 백엔드 전체 테스트, 프런트 테스트·typecheck·build가 성공한다.
- 벤치마크 실행기가 기본 명령으로 실행되고 실패 시에도 보고서를 생성한다.
- 안전 중요 복합 시나리오의 행동 완전성, 첫 행동, 연락처 역할이 100%다.
- 문서의 실행 명령·현재 수치·LLM 적용 상태가 실제 코드와 일치한다.

## 22. 위험과 대응

| 위험 | 대응 |
| --- | --- |
| 행동이 많아져 사용자가 압도됨 | 첫 행동만 항상 펼치고 후속 행동은 최대 3개, 상세는 접기 |
| 백엔드와 프런트 fallback 규칙 불일치 | 프런트에서 전체 계획을 복제하지 않고 공통 최소 안전 안내만 유지 |
| 행동 제목 변경으로 테스트가 깨짐 | 안정적인 `action_id`로 계약·벤치마크 평가 |
| 특정 행동에 잘못된 공식 근거 연결 | 행동별 허용 주제 제한과 주제별 계약 테스트 |
| 연락처 역할 혼동 | 구조화 연락처와 검수된 역할·출처·검증일 관리 |
| 검색 장애로 안전 행동까지 사라짐 | 행동과 출처 검색을 분리하고 출처 실패 시 행동 유지 |
| LLM이 긴급 조치를 추론해 오판 | LLM이 행동 사실·순서·연락처를 변경하지 못하도록 경계 고정 |
| 현재 작업 폴더가 첨부 ZIP보다 오래됨 | 구현 전 기준본 해시·커밋 확인을 필수 선행 단계로 둠 |

## 23. 설계 결정 요약

- 최우선 1개 + 후속 최대 3개를 채택한다.
- 행동 계획은 새 `action_plan.py`의 단일 책임으로 분리한다.
- 배열 첫 원소를 유일한 대표 행동으로 사용한다.
- 안정적인 `action_id`와 구조화 `contacts`를 API에 추가한다.
- 행동·순서·연락처·단계는 규칙 기반이며 LLM이 변경하지 않는다.
- 공식 검색은 행동을 생성하지 않고 행동별 근거만 연결한다.
- 프런트는 서버 순서를 유지하고 첫 행동을 강조하며 후속 상세를 접는다.
- API 실패 시 개인화된 척하지 않는 공통 최소 안전 안내를 제공한다.
- 벤치마크는 다중 행동 완전성, 첫 행동, 금지 행동, 근거, 연락처 역할을 평가한다.
- 구현 전 첨부 ZIP 기준본 동기화와 벤치마크 실행기 복구가 필요하다.
