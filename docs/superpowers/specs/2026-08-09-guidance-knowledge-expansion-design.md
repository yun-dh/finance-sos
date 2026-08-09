# 금융 SOS 공식 대응 지식 확장 설계

## 1. 배경

금융 SOS는 현재 `CaseRetriever`로 유사 사기 사례를 검색하고, `KnowledgeRetriever`로 대응 행동의 공식 근거를 검색한다. 구체적 사례 카탈로그는 24개지만 대응 근거용 공식 지식 문서는 5개뿐이어서, 송금·신고·악성 앱처럼 단어가 겹치는 상황에서 관련성이 낮은 공식 자료가 상위에 노출될 수 있다.

이번 작업은 유사 사례 카탈로그를 늘리는 작업이 아니다. 공식 대응 원문을 확장하고, 원문을 행동 단위 지식으로 구조화하며, 메타데이터 후보 필터와 TF-IDF 순위를 결합해 대응 근거 검색의 범위와 정확도를 높이는 작업이다.

## 2. 목표

- 검증된 공식 원문을 총 25~35개로 확장한다.
- 원문에서 검색 가능한 행동 단위 지식을 50개 이상 만든다.
- 사용자 답변·마스킹된 OCR·추가 설명에서 대응 주제를 추출한다.
- 상황과 대응 주제가 일치하는 지식만 후보로 만든 뒤 기존 문자 n-gram TF-IDF로 순위를 계산한다.
- 대표 상황 30개 이상으로 Top-1 정확도와 Top-3 재현율을 자동 평가한다.
- 적절한 문서가 없을 때 `사기가 아니다`라고 해석하지 않고 안전한 기본 대응을 제공한다.
- 기존 5개 지식 문서 형식을 계속 읽을 수 있게 한다.

## 3. 비목표

- 이번 범위에서 유사 사례 24개를 확장하지 않는다.
- 임베딩 모델, 벡터 데이터베이스, 외부 AI API를 추가하지 않는다.
- LLM이 위험도나 대응 순서를 결정하게 하지 않는다.
- 실행 중 인터넷을 검색하거나 공식 사이트를 실시간 크롤링하지 않는다.
- 경찰 신고, 지급정지, 계정 정지를 서비스가 대신 실행하지 않는다.

## 4. 용어와 책임 분리

- 공식 원문: 금융위원회·금융감독원·경찰청·ECRM·KISA·개인정보보호위원회 등 공식기관이 공개한 웹페이지 또는 자료다.
- 행동 단위 지식: 공식 원문의 내용을 하나의 대응 목적에 맞게 요약·구조화한 검색 단위다.
- `CaseRetriever`: 사용자 상황과 비슷한 사기 수법·구체 사례를 검색한다.
- `KnowledgeRetriever`: 사용자에게 제시할 대응 절차의 공식 근거를 검색한다.
- 규칙 엔진: 위험도와 대응 행동의 우선순위를 결정한다.

`KnowledgeRetriever` 결과는 근거를 보강하지만 위험도를 올리거나 내리지 않는다.

## 5. 공식 자료 범위

대응 근거에는 다음 출처를 우선 사용한다.

- 금융위원회·금융감독원
- 경찰청·사이버범죄 신고시스템(ECRM)
- 한국인터넷진흥원(KISA)·보호나라
- 개인정보보호위원회
- 예금보험공사·한국신용정보원 등 관련 공공기관
- 공통 절차를 보완하는 은행·카드사의 공식 자료

뉴스 기사, 블로그, 커뮤니티, 민간 탐지 서비스의 게시물은 대응 절차의 근거로 저장하지 않는다. 이런 자료는 별도 검증 후 유사 사례 카탈로그 후보로만 취급한다.

목표 분포는 다음과 같다. 수치는 기존 5개 문서를 포함한 최종 최소 목표다.

| 범주 | 공식 원문 목표 | 행동 단위 지식 목표 |
| --- | ---: | ---: |
| 계좌이체·카드 결제 | 5 | 10 |
| 금융정보·신분정보 노출 | 4 | 8 |
| 악성 앱·원격제어·스미싱·큐싱 | 4 | 8 |
| 기관·금융회사·가족 사칭 확인 | 3 | 5 |
| 중고거래·쇼핑몰·미배송 | 3 | 5 |
| 대출·선입금·투자·가상자산 | 5 | 9 |
| 현금·상품권 전달 | 2 | 3 |
| 경찰 신고·증거자료 | 3 | 6 |
| 합계 | 29 | 54 |

공식 자료 검증일인 2026-08-09 기준으로 전기통신금융사기 통합 신고·상담 대표번호는 `1394`다. 결과 화면은 `1394`를 피싱·스미싱 통합 신고·상담의 기본 연락처로 표시하고, 긴급 범죄 신고 `112`, 금융감독원 상담 `1332`, KISA 인터넷·스미싱 상담 `118`의 역할을 구분한다. 연락처는 공식 원문과 함께 회귀 테스트로 관리한다.

## 6. 대응 주제 분류

`action_topics`는 다음 제어 목록만 사용한다.

- `transfer_stop`: 계좌이체·송금 직후 금융회사 연락과 지급정지 확인
- `card_payment`: 카드 결제 피해와 카드정보 노출 대응
- `credential_exposure`: 비밀번호·인증번호·OTP·보안카드 노출 대응
- `identity_exposure`: 신분증·주민등록정보·개인정보 노출 대응
- `malicious_app`: 악성 앱 설치·권한 허용·원격제어·기기 이상 대응
- `smishing_quishing`: 문자 링크·QR·가짜 사이트 대응
- `impersonation_verification`: 기관·금융회사·가족 사칭 확인
- `online_trade`: 중고거래·쇼핑몰·미배송·플랫폼 밖 결제 대응
- `loan_fee`: 대출금 상환·보증금·수수료·선입금 요구 대응
- `investment_crypto`: 투자 리딩방·가상자산·손실복구 사기 대응
- `cash_voucher`: 현금·상품권·상품권 핀번호 전달 대응
- `police_evidence`: 경찰 신고와 증빙자료 준비
- `general_stop`: 구체 주제를 찾지 못했을 때의 추가 행동 중단과 공식 확인

새 주제가 필요하면 제어 목록, 요청 매핑, 평가 fixture를 한 변경에서 함께 갱신한다.

## 7. 데이터 형식

새 공식 원문은 파일 하나에 원문 메타데이터와 여러 `guidance_chunks`를 저장한다.

```json
{
  "document_id": "fss_voice_phishing_response",
  "title": "보이스피싱 피해 대응 안내",
  "institution": "금융감독원",
  "source_url": "https://example.go.kr/official-source",
  "published_at": "2026-01-01",
  "verified_at": "2026-08-09",
  "include_in_similar_cases": false,
  "guidance_chunks": [
    {
      "chunk_id": "transfer_payment_stop",
      "action_topics": ["transfer_stop"],
      "situations": ["victimized"],
      "trigger_features": ["계좌이체", "송금 완료", "수취 계좌"],
      "summary": "송금 피해 직후 거래 금융회사에 연락해 지급정지 가능 여부를 확인하는 절차",
      "content": "공식 원문을 바탕으로 검색에 필요한 대응 조건과 절차를 요약한 내용",
      "steps": [
        "거래 금융회사의 공식 고객센터에 연락한다.",
        "이체 시각·금액·상대 계좌를 준비한다.",
        "상담 접수번호와 상담 시각을 기록한다."
      ],
      "contact": "금융감독원 1332"
    }
  ]
}
```

필수 원문 필드는 `document_id`, `title`, `institution`, `source_url`, `verified_at`, `guidance_chunks`다. 필수 지식 필드는 `chunk_id`, `action_topics`, `situations`, `trigger_features`, `summary`, `content`, `steps`다. `published_at`과 `contact`는 원문에 확인 가능한 값이 있을 때만 기록한다.

`document_id`는 전체 카탈로그에서 유일해야 하고, `chunk_id`는 원문 안에서 유일해야 한다. 런타임 식별자는 `<document_id>:<chunk_id>`로 만든다. `source_url`은 `https://` 공식 원문 URL이어야 한다.

기존 문서의 `content` 배열은 런타임 하위 호환 형식으로 계속 읽을 수 있게 한다. 기존 형식은 각 문단을 지식 조각으로 읽되 `action_topics`, `situations`, `trigger_features`, `steps`, `contact`를 빈 값으로 설정한다. 다만 현재 카탈로그의 기존 5개 파일은 이번 작업에서 모두 `guidance_chunks` 형식으로 마이그레이션하며, 카탈로그 수량·필수 필드 검증은 마이그레이션이 끝난 새 형식을 기준으로 한다. 하위 호환 로더는 테스트 fixture와 이전 형식 자료를 안전하게 읽기 위해 유지한다.

## 8. 주제 추출

`guidance_topics_for(request: AnalyzeRequest) -> tuple[str, ...]`를 `backend/app/services/retrieval.py`에 추가한다. LLM을 사용하지 않고 기존 답변 값과 마스킹된 OCR·추가 설명 키워드를 결정적으로 매핑한다. 하나의 입력이 복수 주제에 해당하면 모두 반환하되, 반환 순서는 제어 목록 순서로 고정한다.

예시는 다음과 같다.

- `financial_loss=transfer` → `transfer_stop`
- `financial_loss=payment` 또는 `exposed_info=card_details` → `card_payment`
- `exposed_info=credentials|verification_code` → `credential_exposure`
- `exposed_info=identity_document|account_number` → `identity_exposure`
- `app_action=installed|permission_allowed|remote_control|security_app_deleted` → `malicious_app`
- `digital_action=link_clicked|qr_scanned|attachment_opened` → `smishing_quishing`
- `digital_action=app_downloaded` → `smishing_quishing`, `malicious_app`
- `caller_claim=financial_institution|law_enforcement|delivery_or_public|family_or_friend|loan_or_investment` → `impersonation_verification`
- `caller_claim=trade_seller` → `online_trade`
- `trade_status` 값 → `online_trade`
- `requested_action=transfer_or_withdrawal` → `transfer_stop`
- `requested_action=info_or_code` → `credential_exposure`, `identity_exposure`
- `requested_action=app_or_remote` → `malicious_app`
- `requested_action=secrecy_or_isolation` → `impersonation_verification`
- `requested_action=loan_repayment|upfront_fee` → `loan_fee`
- 투자·가상자산·리딩방 OCR 키워드 → `investment_crypto`
- 현금·상품권·핀번호 OCR 또는 답변 값 → `cash_voucher`
- 피해 상황 또는 신고·증빙자료 행동 검색 → `police_evidence`

민감한 원문 입력은 저장하거나 로그에 출력하지 않는다. OCR과 `additional_info`는 현재 `mask_sensitive_data()`를 거친 검색 문자열로 합쳐서만 사용한다.

## 9. 검색 알고리즘

`KnowledgeRetriever.search()`는 검색 문자열 외에 `topics`, `situation`, `top_k`를 받을 수 있게 확장한다. 기존 호출은 인자를 생략해 동일하게 동작한다.

검색 순서는 다음과 같다.

1. `situation`이 주어지면 해당 상황을 포함하거나 상황 제한이 없는 지식만 남긴다.
2. `topics`가 하나 이상이면 `action_topics`가 하나 이상 겹치는 지식만 후보로 남긴다.
3. 특정 주제 후보가 하나도 없을 때만 `general_stop` 지식으로 fallback하고, 이 재검색의 유효 주제도 `general_stop`으로 바꿔 안전 안내가 0점으로 제거되지 않게 한다.
4. 후보 텍스트는 제목, 요약, 본문, 트리거 특징을 결합한다.
5. 기존 문자 단위 TF-IDF n-gram 코사인 유사도를 계산한다.
6. 주제 점수는 `일치한 지식 주제 수 / 해당 지식의 전체 주제 수`로 계산한다.
7. 최종 점수는 `TF-IDF 0.75 + 주제 점수 0.25`로 계산한다. 주제가 없는 기존 호출은 TF-IDF 점수만 사용한다.
8. 동일한 `source_url`은 가장 높은 점수의 지식 하나만 결과에 남긴다.
9. 점수가 0인 결과는 제외하고 `top_k`개를 반환한다.

`official_sources_for()`는 행동별 주제를 명시적으로 전달한다. 전체 사용자 상황 검색은 보조 검색으로만 사용한다. 한 대응 카드에는 서로 다른 공식 원문을 최대 2개까지 표시한다.

## 10. 검색 실패와 오류 처리

- 특정 주제 후보가 없으면 `general_stop` 문서를 검색한다.
- fallback에도 적절한 문서가 없으면 `sources=[]`를 반환하고 기존 규칙 기반 행동은 유지한다.
- 검색 결과가 없다는 사실을 `사기가 아니다` 또는 `안전하다`로 해석하지 않는다.
- 결과 화면은 공식 근거를 찾지 못했음을 알리고, 추가 송금·정보 입력 중단과 거래 금융회사·통합 신고·상담 1394·긴급신고 112·금융감독원 1332·KISA 118 등 상황에 맞는 공식 상담 경로를 유지한다.
- JSON 파싱 실패, 필수 필드 누락, 허용되지 않은 주제, 중복 ID가 있는 문서는 런타임 인덱스에서 제외하고 경고를 기록한다.
- 한 문서 오류로 전체 검색 인덱스 생성을 실패시키지 않는다.
- 검증 명령과 테스트에서는 오류 문서가 하나라도 있으면 실패시켜 배포 전에 수정하게 한다.

## 11. 카탈로그 검증

카탈로그 검증은 다음을 확인한다.

- 공식 원문 25개 이상
- 행동 단위 지식 50개 이상
- 필수 필드 존재와 비어 있지 않은 값
- `document_id`와 런타임 지식 ID의 유일성
- `source_url`의 HTTPS 형식
- `action_topics`가 제어 목록에 포함됨
- `situations`가 `suspicious`, `victimized` 중 하나 이상임
- `steps`가 한 개 이상임
- 동일 원문 URL을 여러 파일로 중복 저장하지 않음
- `verified_at`이 `YYYY-MM-DD` 형식임

오래된 `verified_at`은 데이터 오류로 즉시 실패시키지 않고 갱신 필요 경고로 구분한다.

## 12. 검색 평가

`backend/tests/fixtures/guidance_retrieval_cases.json`에 대표 상황을 30개 이상 저장한다. 각 fixture는 요청 입력, 기대 주제, 기대하는 1위 지식 ID 또는 허용되는 지식 ID 목록을 가진다.

평가 범위에는 다음 상황이 반드시 포함된다.

- 계좌이체 완료와 지급정지
- 카드번호·CVC 전달 또는 모르는 카드 결제
- 비밀번호·OTP·보안카드 노출
- 신분증 사진·개인정보 전달
- 악성 앱 설치·권한 허용·원격제어
- 문자 링크·QR 스캔·가짜 사이트 입력
- 기관·금융회사·가족 사칭
- 중고거래 송금·미배송·판매자 연락 두절
- 대출 선입금·보증금·수수료 요구
- 투자 리딩방·가상자산·손실복구
- 현금 전달·상품권 핀번호 전달
- 경찰 신고와 증빙자료 준비
- 어떤 분류에도 충분히 해당하지 않는 모호한 입력

합격 기준은 다음과 같다.

- 전체 대표 상황 Top-1 정확도 80% 이상
- 기대 지식이 Top-3 안에 포함되는 비율 90% 이상
- 핵심 주제가 다른 문서가 1위가 되는 필수 안전 시나리오 0건
- 검색 결과가 없는 상황에서 안전 fallback 동작
- 기존 문서 형식 하위 호환 테스트 통과
- 전체 백엔드 테스트와 프론트 타입 검사·프로덕션 빌드 통과

## 13. 데이터 흐름

```text
질문 답변 + 추가 설명 + 마스킹된 OCR
  → guidance_topics_for()
  → 상황·주제 메타데이터 후보 필터
  → 후보 지식 TF-IDF 벡터 검색
  → TF-IDF 점수 + 주제 일치 점수
  → 출처 URL 중복 제거
  → 행동별 공식 근거 최대 2개
  → 기존 규칙 기반 대응 카드에 표시
```

유사 사례 검색은 계속 별도의 `CaseRetriever` 경로를 사용한다.

## 14. 갱신 방식

이번 단계에서는 공식 자료를 사람이 확인해 JSON으로 저장한다. 새 자료를 추가할 때는 원문 URL과 게시일을 확인하고, 행동 단위로 요약하며, `verified_at`을 기록한다. 서버 재시작 또는 `KnowledgeRetriever.refresh()` 호출 시 인덱스를 다시 만든다.

자동 수집은 후속 범위다. 자동화할 때는 이용약관·robots 정책, 원문 변경 감지, 이전 버전 보존, 검수 전 미노출을 별도로 설계한다.

## 15. 완료 조건

- 공식 원문 25개 이상과 행동 단위 지식 50개 이상이 검증을 통과한다.
- 13개 대응 주제의 요청 매핑과 검색 후보 필터가 구현된다.
- 대표 상황 30개 이상의 검색 평가가 Top-1 80%, Top-3 90% 기준을 만족한다.
- 공식 근거가 없는 상황의 안전 fallback이 동작한다.
- 기존 5개 문서와 기존 API 호출이 깨지지 않는다.
- 위험도와 행동 순서는 계속 규칙 기반으로 결정된다.
- 통합 신고·상담 `1394`, 긴급신고 `112`, 금융감독원 `1332`, KISA `118`의 역할이 화면과 테스트에 반영된다.
- README와 팀 인수인계 문서에 새 카탈로그 형식과 갱신 절차가 반영된다.
