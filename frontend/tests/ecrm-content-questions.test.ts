import assert from 'node:assert/strict'
import test from 'node:test'

import { getEcrmContentQuestions } from '../lib/ecrm-content-questions.ts'

test('추천 세부유형에 맞는 질문만 반환한다', () => {
  const questions = getEcrmContentQuestions('직거래 사기')
  assert.ok(questions.length > 0)
  assert.match(questions[0].label, /물건/)
  assert.deepEqual(getEcrmContentQuestions('알 수 없는 유형'), [])
})

test('유형이 없으면 추가 질문을 만들지 않는다', () => {
  assert.deepEqual(getEcrmContentQuestions(null), [])
})
