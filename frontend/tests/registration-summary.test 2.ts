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
