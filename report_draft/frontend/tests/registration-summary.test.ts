import assert from 'node:assert/strict'
import test from 'node:test'

import {
  countMaskedSensitiveData,
  createDamageReportDraft,
  createRegistrationSummary,
  type DamageReportInput,
} from '../lib/registration-summary.ts'

const emptyReportInput: DamageReportInput = {
  phone: '',
  account: '',
  bank: '',
  amount: '',
  occurredAt: '',
  serviceOrPlace: '',
  counterpartyIdentity: '',
  incidentNarrative: '',
  currentSituation: '',
  evidenceMaterials: [],
}

test('내부 답변 ID를 한국어 표시명으로 변환한다', () => {
  const summary = createRegistrationSummary({
    financial_loss: 'transfer',
    exposed_info: ['account_number', 'credentials'],
    requested_action: ['transfer_or_withdrawal', 'app_or_remote'],
    transaction_timing: 'today',
    additional_demand: 'yes',
  })
  const visibleText = JSON.stringify(summary)

  assert.match(visibleText, /계좌이체·송금/)
  assert.match(visibleText, /비밀번호·금융앱 로그인 정보/)
  assert.match(visibleText, /오늘 또는 24시간 이내/)
  assert.doesNotMatch(visibleText, /\btransfer\b|\bcredentials\b|\bapp_or_remote\b/)
})

test('마스킹 토큰 종류별 개수를 세고 원문 값은 생성하지 않는다', () => {
  const detections = countMaskedSensitiveData(
    '[전화번호] [전화번호] [계좌번호] [카드번호] [주민등록번호] [이메일] [이메일]',
  )

  assert.deepEqual(detections.map(item => [item.id, item.count]), [
    ['phone', 2],
    ['account', 1],
    ['card', 1],
    ['resident', 1],
    ['email', 2],
  ])
  assert.equal(detections[0]?.message, '전화번호 정보 2개가 감지되어 가려졌습니다.')
})

test('신고 준비 체크리스트와 다운로드되는 피해 신고 초안을 분리한다', () => {
  const answers = {
    financial_loss: 'transfer',
    requested_action: ['transfer_or_withdrawal'],
  }
  const preparation = createRegistrationSummary(answers)
  const draft = createDamageReportDraft(answers, emptyReportInput)

  assert.ok(preparation.evidenceChecklist.includes('신분증'))
  assert.doesNotMatch(draft.text, /준비 체크리스트|☐ 신분증|확인된 위험 신호|risk_level/)
  assert.match(draft.text, /사이버사기 피해 신고 내용 초안/)
  assert.match(draft.text, /\[직접 작성 필요\]/)
})

test('신고 초안은 직접 입력과 명시적 답변만 사실관계로 정리한다', () => {
  const draft = createDamageReportDraft({
    financial_loss: 'payment',
    exposed_info: ['contact_basic'],
    requested_action: ['info_or_code'],
    additional_demand: 'no',
    digital_action: ['link_clicked'],
  }, {
    phone: '010-9999-8888',
    account: '123-456-789',
    bank: '테스트은행',
    amount: '100,000원',
    occurredAt: '2026-08-13T10:00',
    serviceOrPlace: '중고거래 앱',
    counterpartyIdentity: '판매자 닉네임',
    incidentNarrative: '판매 게시물을 보고 연락했습니다.\n상대방이 결제를 요청했습니다.',
    currentSituation: '현재 상대방의 답변을 기다리고 있습니다.',
    evidenceMaterials: ['문자·메신저 대화내역'],
  })

  assert.match(draft.text, /피해 유형: 카드·간편결제·소액결제/)
  assert.match(draft.text, /상대방 이름·닉네임·아이디: 판매자 닉네임/)
  assert.match(draft.text, /사용자가 한 행동: .*링크를 누름/)
  assert.match(draft.text, /문자·메신저 대화내역/)
  assert.doesNotMatch(draft.text, /긴급|위험 신호|사기범|범인|분석 요약/)
  assert.deepEqual(draft.missingFields, [])
})

test('실제로 보유했다고 선택하지 않은 증거자료는 신고 초안에 넣지 않는다', () => {
  const draft = createDamageReportDraft({}, {
    ...emptyReportInput,
    evidenceMaterials: ['통화내역'],
  })

  assert.match(draft.text, /- 통화내역/)
  assert.doesNotMatch(draft.text, /이체확인증|메신저 대화내역|프로필 캡처/)
})

test('신고 초안은 7개 핵심 항목의 작성도와 누락 항목 이동 대상을 제공한다', () => {
  const draft = createDamageReportDraft({}, {
    ...emptyReportInput,
    occurredAt: '2026-08-31T14:00',
    evidenceMaterials: ['통화내역'],
  })

  assert.deepEqual(draft.completion, { completed: 2, total: 7 })
  assert.deepEqual(draft.missingFieldTargets, [
    { label: '피해 금액', targetId: 'report-amount' },
    { label: '연락·거래 서비스 또는 장소', targetId: 'report-service-or-place' },
    { label: '상대방 이름·닉네임·아이디', targetId: 'report-counterparty-identity' },
    { label: '피해 발생·진행 경위', targetId: 'report-incident-narrative' },
    { label: '피해 후 현재 상황', targetId: 'report-current-situation' },
  ])
})

test('신고 초안 검토 내용은 상담자가 읽는 순서의 섹션으로 구조화한다', () => {
  const draft = createDamageReportDraft({
    financial_loss: 'transfer',
    requested_action: ['transfer_or_withdrawal'],
    additional_demand: 'yes',
  }, {
    ...emptyReportInput,
    amount: '500,000원',
    occurredAt: '2026-08-31T14:00',
    serviceOrPlace: '메신저',
    counterpartyIdentity: '상대방 닉네임',
    incidentNarrative: '대출 상담이라고 연락했습니다.',
    currentSituation: '추가 송금을 요구하고 있습니다.',
    evidenceMaterials: ['문자·메신저 대화내역', '이체확인증·결제내역서·입출금 거래내역'],
  })

  assert.deepEqual(
    draft.reviewSections.map(section => section.title),
    ['피해 개요', '상대방·거래 정보', '시간순 피해 경위', '피해 후 현재 상황', '보유 증거자료'],
  )
  assert.deepEqual(draft.reviewSections[0]?.items, [
    { label: '피해 일시', value: '2026-08-31T14:00', targetId: 'report-occurred-at' },
    { label: '피해 금액', value: '500,000원', targetId: 'report-amount' },
    { label: '피해 유형', value: '계좌이체·송금' },
    { label: '연락·거래 서비스 또는 장소', value: '메신저', targetId: 'report-service-or-place' },
  ])
  assert.deepEqual(draft.reviewSections[4]?.items, [
    {
      label: '보유하거나 제출할 자료',
      value: '문자·메신저 대화내역\n이체확인증·결제내역서·입출금 거래내역',
      targetId: 'report-evidence-materials',
    },
  ])
})
