import assert from 'node:assert/strict'
import test from 'node:test'

import {
  countMaskedSensitiveData,
  createDamageReportDraft,
  createSituationSummaryPreview,
  createRegistrationSummary,
  extractPhoneCandidates,
  type DamageReportInput,
} from '../lib/registration-summary.ts'

const emptyReportInput: DamageReportInput = {
  phone: '',
  email: '',
  account: '',
  bank: '',
  amount: '',
  occurredAt: '',
  serviceOrPlace: '',
  counterpartyIdentity: '',
  damageDetails: '',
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

test('신고 준비 안내와 다운로드되는 피해 신고 초안을 분리한다', () => {
  const answers = {
    financial_loss: 'transfer',
    requested_action: ['transfer_or_withdrawal'],
  }
  const preparation = createRegistrationSummary(answers)
  const draft = createDamageReportDraft(answers, emptyReportInput)

  assert.ok(preparation.evidenceChecklist.some(item => item.includes('메신저 대화')))
  assert.ok(preparation.evidenceChecklist.every(item => !item.includes('본인 신분증 이미지')))
  assert.doesNotMatch(draft.text, /준비 체크리스트|☐ 신분증|확인된 위험 신호|risk_level/)
  assert.match(draft.text, /상황 요약 정리/)
  assert.doesNotMatch(draft.text, /\[직접 작성 필요\]/)
  assert.doesNotMatch(draft.text, /신고 이유/)
})

test('OCR 전화번호 후보를 정규화하고 중복을 제거한다', () => {
  const candidates = extractPhoneCandidates(
    '연락처 010 1234 5678, 같은 번호 010-1234-5678, 사무실 02.345.6789, 주문번호 202609031234',
  )

  assert.deepEqual(candidates, ['010-1234-5678', '02-345-6789'])
})

test('ECRM 진술 필수 구조를 초안에 명시한다', () => {
  const draft = createDamageReportDraft({}, emptyReportInput)

  assert.match(draft.text, /1\. 상대방\(피신고인으로 추정되는 사람\) 정보/)
  assert.match(draft.text, /2\. 피해 일시/)
  assert.match(draft.text, /3\. 피해 장소/)
  assert.match(draft.text, /4\. 피해 내역/)
  assert.match(draft.text, /5\. 범죄 피해 과정/)
  assert.doesNotMatch(draft.text, /신고 이유/)
  assert.match(draft.text, /질문 답변과 확인한 자료를 바탕으로 상황을 정리한 참고 문서/)
  assert.ok(draft.missingFields.includes('구체적인 피해 내역'))
  assert.ok(!draft.missingFields.includes('신고 이유'))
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
    email: 'seller@example.com',
    account: '123-456-789',
    bank: '테스트은행',
    amount: '100,000원',
    occurredAt: '2026-08-13T10:00',
    serviceOrPlace: '중고거래 앱',
    counterpartyIdentity: '판매자 닉네임',
    damageDetails: '휴대전화를 구매하기 위해 100,000원을 결제했으나 물품을 받지 못했습니다.',
    incidentNarrative: '판매 게시물을 보고 연락했습니다.\n상대방이 결제를 요청했습니다.',
    currentSituation: '현재 상대방의 답변을 기다리고 있습니다.',
    evidenceMaterials: ['문자·메신저 대화내역'],
  })

  assert.match(draft.text, /- 유형: 카드·간편결제·소액결제/)
  assert.match(draft.text, /상대방 이름·닉네임·아이디: 판매자 닉네임/)
  assert.match(draft.text, /이메일: seller@example\.com/)
  assert.match(draft.text, /- 내가 한 행동·노출 정보: .*링크를 누름/)
  assert.match(draft.text, /- 손실 내용: 휴대전화를 구매하기 위해/)
  assert.doesNotMatch(draft.text, /수사를 요청하는 이유와 현재 요청사항/)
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

test('입력하지 않은 값은 초안에서 제외하고 피해 항목은 개괄식으로 정리한다', () => {
  const draft = createDamageReportDraft(
    {
      financial_loss: 'transfer',
      exposed_info: 'contact_basic',
    },
    {
      ...emptyReportInput,
      account: '3120196343921',
      bank: 'NH농협은행',
      amount: '140,000원',
      damageDetails: '이체 후 약속한 상품을 받지 못했습니다.',
      incidentNarrative: '상대방과 통화 후 계좌이체를 했습니다.',
    },
  )

  assert.match(draft.text, /- 유형: 계좌이체·송금/)
  assert.match(draft.text, /- 피해 금액: 140,000원/)
  assert.match(draft.text, /- 전달·노출 정보: 이름·연락처·주소/)
  assert.doesNotMatch(draft.text, /- 이메일:/)
  assert.doesNotMatch(draft.text, /\[직접 작성 필요\]/)
  assert.doesNotMatch(draft.text, /신고 이유/)
})

test('AI가 만든 개괄식 내용을 최종 초안에서 문장 안에 중첩하지 않는다', () => {
  const draft = createDamageReportDraft(
    { financial_loss: 'transfer' },
    {
      ...emptyReportInput,
      damageDetails: '유형: 계좌이체 및 송금\n피해 금액: 140,000원\n전달한 정보: 이름 및 주소 전달',
      incidentNarrative: '접촉 경로: 전화\n상대방 요구: 송금\n피해 발생 시각: 2026년 8월 28일 21시 27분',
      currentSituation: '상대방과 연락이 끊겼습니다.',
    },
  )

  assert.match(draft.text, /- 유형: 계좌이체 및 송금/)
  assert.match(draft.text, /- 피해 금액: 140,000원/)
  assert.doesNotMatch(draft.text, /- 손실 내용: 유형:/)
  assert.doesNotMatch(draft.text, /- 피해 발생·진행 경위: 접촉 경로:/)
})

test('상황 요약 미리보기는 세 가지 초안과 확인된 핵심 정보를 구분해 합친다', () => {
  const preview = createSituationSummaryPreview({
    ...emptyReportInput,
    counterpartyIdentity: '판매자 닉네임',
    occurredAt: '2026-08-13T10:00',
    serviceOrPlace: '중고거래 앱',
    damageDetails: '상품 대금을 보냈지만 물품을 받지 못했습니다.',
    incidentNarrative: '판매 게시물을 보고 연락했고 상대방의 계좌로 송금했습니다.',
    currentSituation: '현재 상대방과 연락이 끊겼습니다.',
  })

  assert.match(preview, /상대방 정보: 판매자 닉네임/)
  assert.match(preview, /발생 시점: 2026년 8월 13일 10시 00분/)
  assert.match(preview, /연락·거래 경로: 중고거래 앱/)
  assert.match(preview, /피해·노출 내용: 상품 대금을 보냈지만/)
  assert.match(preview, /발생·진행 경위: 판매 게시물을 보고 연락했고/)
  assert.match(preview, /현재 상황·원하는 조치: 현재 상대방과 연락이 끊겼습니다/)
})

test('상황 요약 미리보기는 비어 있는 항목을 가짜 내용으로 채우지 않는다', () => {
  const preview = createSituationSummaryPreview({
    ...emptyReportInput,
    damageDetails: '이름·연락처·주소를 전달했습니다.',
  })

  assert.equal(preview, '피해·노출 내용: 이름·연락처·주소를 전달했습니다.')
  assert.doesNotMatch(preview, /확인된 내용 없음/)
})

test('상황 요약 미리보기는 반복된 문장을 한 번만 보여준다', () => {
  const preview = createSituationSummaryPreview({
    ...emptyReportInput,
    damageDetails: '이름·연락처·주소를 전달했습니다. 현재까지 금전 피해는 확인되지 않았습니다. 이름·연락처·주소를 전달했습니다.',
  })

  assert.equal(
    preview,
    '피해·노출 내용: 이름·연락처·주소를 전달했습니다. 현재까지 금전 피해는 확인되지 않았습니다.',
  )
})
