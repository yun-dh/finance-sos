import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

import {
  getAdaptiveQuestionIds,
  type PlannerAnswers,
  type PlannerChannel,
  type PlannerSituation,
} from '../lib/question-planner.ts'


interface BenchmarkCase {
  case_id: string
  situation: PlannerSituation
  channels: PlannerChannel[]
  answers: PlannerAnswers
  expected_question_ids: string[]
}

const cases = JSON.parse(
  readFileSync(new URL('./fixtures/question-benchmark-cases.json', import.meta.url), 'utf8'),
) as BenchmarkCase[]

test('대표 입력에서 적합한 공통·경로별·조건부 질문만 선택한다', () => {
  assert.ok(cases.length >= 6)
  for (const benchmark of cases) {
    assert.deepEqual(
      getAdaptiveQuestionIds(benchmark.situation, benchmark.channels, benchmark.answers),
      benchmark.expected_question_ids,
      benchmark.case_id,
    )
  }
})

test('문자 입력에는 온라인 거래나 앱 전용 질문을 섞지 않는다', () => {
  const ids = getAdaptiveQuestionIds('suspicious', ['message'], {})

  assert.equal(ids.includes('trade_status'), false)
  assert.equal(ids.includes('app_action'), false)
})
