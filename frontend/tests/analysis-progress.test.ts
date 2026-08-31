import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

const pageSource = readFileSync(
  new URL('../app/page.tsx', import.meta.url),
  'utf8',
)

test('분석 진행 화면은 API 응답과 무관한 시간 기반 자동 진행을 사용하지 않는다', () => {
  assert.doesNotMatch(pageSource, /setInterval\(/)
})

test('분석 진행 화면은 실제 단계를 가장하지 않고 단일 로딩 안내만 표시한다', () => {
  assert.match(pageSource, /상황을 정리하고 있어요/)
  assert.match(pageSource, /잠시만 기다려 주세요\./)
  assert.doesNotMatch(pageSource, /입력 자료 정리 중/)
  assert.doesNotMatch(pageSource, /의심 신호 확인 중/)
  assert.doesNotMatch(pageSource, /유사 사례 비교 중/)
  assert.doesNotMatch(pageSource, /대응 방법 정리 중/)
})

test('분석 요청 완료 전에는 결과 화면으로 이동하지 않는다', () => {
  assert.match(
    pageSource,
    /screen !== 'analyzing' \|\| analysisPending/,
  )
})
