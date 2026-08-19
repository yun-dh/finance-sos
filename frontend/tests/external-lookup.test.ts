import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

import { getExternalLookupStatusLabel } from '../lib/analysis-flow.ts'

const pageSource = readFileSync(
  new URL('../app/page.tsx', import.meta.url),
  'utf8',
)
const analysisFlowSource = readFileSync(
  new URL('../lib/analysis-flow.ts', import.meta.url),
  'utf8',
)

test('외부 조회 상태를 안전 단정 없이 사용자 문구로 변환한다', () => {
  assert.equal(getExternalLookupStatusLabel('detected'), '위험 URL이 확인됐어요')
  assert.equal(getExternalLookupStatusLabel('not_detected'), '알려진 위험 목록에서 발견되지 않았어요')
  assert.equal(getExternalLookupStatusLabel('mentions_found'), '공개 검색 정황이 발견됐어요')
  assert.equal(getExternalLookupStatusLabel('no_public_mentions'), '공개 검색에서 관련 문서를 찾지 못했어요')
  assert.equal(getExternalLookupStatusLabel('unavailable'), '외부 조회를 완료하지 못했어요')
})

test('결과 화면이 외부 조회 결과와 provider 출처를 표시한다', () => {
  assert.match(pageSource, /external_lookup/)
  assert.match(pageSource, /외부 안전성 조회/)
  assert.match(analysisFlowSource, /공개 검색 정황이 발견됐어요/)
  assert.match(pageSource, /Google Web Risk/)
  assert.match(pageSource, /NAVER 검색 API/)
})
