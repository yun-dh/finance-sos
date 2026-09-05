import assert from 'node:assert/strict'
import test from 'node:test'

import { getEcrmContentQuestions } from '../lib/ecrm-content-questions.ts'

test('추천 세부유형에 맞는 질문만 반환한다', () => {
  const questions = getEcrmContentQuestions('로맨스스캠')
  assert.equal(questions.length, 19)
  assert.match(questions[0].label, /피해 내용/)
  assert.deepEqual(getEcrmContentQuestions('알 수 없는 유형'), [])
})

test('유형이 없으면 추가 질문을 만들지 않는다', () => {
  assert.deepEqual(getEcrmContentQuestions(null), [])
})

test('실제 질문이 검증되지 않은 유형은 빈 목록을 반환한다', () => {
  assert.deepEqual(getEcrmContentQuestions('직거래사기'), [])
  assert.deepEqual(getEcrmContentQuestions('스미싱'), [])
})
test('처벌 의사 및 신고 소송 사실 확인은 직접 답하도록 한다', () => {
  const questions = getEcrmContentQuestions('로맨스스캠')
  for (const id of ['romance_15', 'romance_16', 'romance_17', 'romance_18']) {
    assert.equal(questions.find(q => q.id === id)?.manual, true)
  }
})
