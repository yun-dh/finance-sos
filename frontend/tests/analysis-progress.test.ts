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

test('분석 요청 완료 전에는 결과 화면으로 이동하지 않는다', () => {
  assert.match(
    pageSource,
    /screen !== 'analyzing' \|\| analysisPending/,
  )
})
