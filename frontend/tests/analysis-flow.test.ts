import assert from 'node:assert/strict'
import test from 'node:test'

import {
  ANALYSIS_MIN_DURATION_MS,
  getExternalLookupTargets,
  getSimilarCaseDisplayState,
  getRemainingAnalysisDelay,
  getAnalysisResultState,
} from '../lib/analysis-flow.ts'

test('분석 요청이 빨리 끝나도 최소 분석 화면 시간을 채울 만큼 기다린다', () => {
  assert.equal(
    getRemainingAnalysisDelay(1_000, 1_100),
    ANALYSIS_MIN_DURATION_MS - 100,
  )
})

test('분석 요청이 최소 시간보다 오래 걸리면 추가 지연을 두지 않는다', () => {
  assert.equal(
    getRemainingAnalysisDelay(1_000, 1_000 + ANALYSIS_MIN_DURATION_MS + 1),
    0,
  )
})

test('URL·전화번호·첨부자료가 있으면 외부 조회 동의 단계가 필요하다', () => {
  assert.deepEqual(
    getExternalLookupTargets({
      additionalInfo: { url: 'https://example.com', phone: '' },
      hasAttachment: false,
    }),
    { hasUrl: true, hasPhone: false, hasAttachment: false, required: true },
  )
  assert.equal(
    getExternalLookupTargets({ additionalInfo: {}, hasAttachment: true }).required,
    true,
  )
})

test('외부 조회 대상이 없어도 공식기관 사례 보완 검색 동의를 받을 수 있다', () => {
  assert.deepEqual(
    getExternalLookupTargets({ additionalInfo: {}, hasAttachment: false }),
    { hasUrl: false, hasPhone: false, hasAttachment: false, required: true },
  )
})

test('분석 API 요청이 실패하면 결과 대신 오류 상태를 표시한다', () => {
  assert.equal(getAnalysisResultState(true), 'error')
  assert.equal(getAnalysisResultState(false), 'ready')
})

test('신뢰 기준을 넘는 유사 사례가 없으면 빈 결과 안내를 표시한다', () => {
  assert.equal(getSimilarCaseDisplayState(0), 'empty')
  assert.equal(getSimilarCaseDisplayState(2), 'results')
})
