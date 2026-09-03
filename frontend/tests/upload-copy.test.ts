import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'


const pageSource = readFileSync(
  new URL('../app/page.tsx', import.meta.url),
  'utf8',
)

test('자료 업로드 제목은 선택 채널을 특정 화면으로 단정하지 않는다', () => {
  assert.doesNotMatch(pageSource, /관련 화면을 올려주세요/)
  assert.match(pageSource, /피해와 관련된 자료가 있다면 올려주세요/)
  assert.match(pageSource, /확인하고 싶은 자료가 있다면 올려주세요/)
})

test('선택 채널은 업로드할 자료의 예시를 설명하는 데만 사용한다', () => {
  assert.match(pageSource, /selectedChannelLabels}에서 확인한 이체·거래·대화 내역/)
  assert.match(pageSource, /selectedChannelLabels}에서 받은 메시지·통화·앱 화면/)
})
