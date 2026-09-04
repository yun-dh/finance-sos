import assert from 'node:assert/strict'
import test from 'node:test'

import {
  ANALYSIS_FAILURE_GUIDANCE,
  getContactHref,
  getDisplayedActionNumbers,
  getPrimaryAction,
  getRecommendedActionContacts,
  groupActionsByPriority,
} from '../lib/action-plan.ts'
import type { AnalysisAction } from '../lib/api.ts'

const actions: AnalysisAction[] = [
  {
    action_id: 'isolate_compromised_device',
    title: '기기 격리',
    description: '네트워크를 끕니다.',
    priority: 'now',
    contacts: [
      { contact_id: 'police_112', kind: 'phone', label: '경찰 긴급신고', value: '112', role: '피해 신고', href: 'tel:112' },
    ],
    steps: ['Wi-Fi 끄기'],
    sources: [],
  },
  {
    action_id: 'request_transfer_stop',
    title: '지급정지',
    description: '금융회사에 연락합니다.',
    priority: 'now',
    contacts: [
      { contact_id: 'transaction_financial_company', kind: 'institution', label: '거래 금융회사', value: '공식 고객센터', role: '지급정지 확인' },
      { contact_id: 'police_112', kind: 'phone', label: '경찰 긴급신고', value: '112', role: '피해 신고', href: 'tel:112' },
    ],
    steps: ['공식 번호 사용'],
    sources: [],
  },
  {
    action_id: 'preserve_evidence_and_report',
    title: '증거 보존',
    description: '자료를 보관합니다.',
    priority: 'check',
    contacts: [
      { contact_id: 'ecrm', kind: 'web', label: '경찰청 ECRM', value: '온라인 신고', role: '사이버범죄 신고', href: 'https://ecrm.police.go.kr/minwon/main' },
    ],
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

test('화면에 표시되는 대응 번호는 그룹 렌더링 순서로 다시 매긴다', () => {
  const reorderedActions: AnalysisAction[] = [
    actions[0],
    actions[2],
    actions[1],
  ]

  const numbers = getDisplayedActionNumbers(reorderedActions)

  assert.equal(numbers.get('isolate_compromised_device'), 1)
  assert.equal(numbers.get('request_transfer_stop'), 2)
  assert.equal(numbers.get('preserve_evidence_and_report'), 3)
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

test('신고·상담 추천은 대응 방안 연락처를 중복 없이 서버 순서대로 사용한다', () => {
  const recommended = getRecommendedActionContacts(actions)

  assert.deepEqual(recommended.map(contact => contact.contact_id), [
    'police_112',
    'transaction_financial_company',
    'ecrm',
  ])
})

test('분석 실패 안내는 개인화 결과가 아닌 세 가지 공통 안전 행동이다', () => {
  assert.equal(ANALYSIS_FAILURE_GUIDANCE.verifiedAt, '2026-08-30')
  assert.equal(ANALYSIS_FAILURE_GUIDANCE.steps.length, 3)
  assert.match(ANALYSIS_FAILURE_GUIDANCE.steps.join(' '), /금융회사 또는 112/)
  assert.match(ANALYSIS_FAILURE_GUIDANCE.steps.join(' '), /118/)
})
