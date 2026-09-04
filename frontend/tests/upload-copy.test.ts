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

test('홈 화면의 보조 설명과 OCR 개인정보 안내 카드를 표시하지 않는다', () => {
  assert.doesNotMatch(pageSource, /사기인지 확신하지 않아도 괜찮아요/)
  assert.doesNotMatch(pageSource, /의심되는 연락부터 이미 발생한 피해까지/)
  assert.doesNotMatch(pageSource, /업로드 전에 <strong>주민등록번호, 계좌 비밀번호<\/strong>/)
  assert.doesNotMatch(pageSource, /이미지에서 읽은 글자는 민감정보 패턴을 가린 뒤 OpenAI로 보내/)
})
