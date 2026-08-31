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
