import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import test from 'node:test'

test('결과 화면은 행동과 대응 안내를 외부 조회·사례보다 먼저 배치한다', () => {
  const source = readFileSync(resolve(process.cwd(), 'app/page.tsx'), 'utf8')
  const orderEntries = [
    'summary: 1',
    'response: 2',
    'externalLookup: 3',
    'similarCases: 4',
  ]
  const positions = orderEntries.map(entry => source.indexOf(entry))

  assert.ok(positions.every(position => position >= 0))
  assert.deepEqual([...positions].sort((a, b) => a - b), positions)
  assert.match(source, /order: RESULT_SECTION_ORDER\.response/)
  assert.match(source, /order=\{RESULT_SECTION_ORDER\.externalLookup\}/)
  assert.match(source, /order: RESULT_SECTION_ORDER\.similarCases/)
})

test('신고 초안 작성 화면이 열리면 분석 결과 패널은 숨겨진다', () => {
  const source = readFileSync(resolve(process.cwd(), 'app/page.tsx'), 'utf8')
  const panelStart = source.indexOf('id="result-panel-analysis"')
  const analysisPanel = source.slice(panelStart, source.indexOf('\n        >', panelStart))

  assert.match(analysisPanel, /hidden=\{activeView !== 'analysis'\}/)
  assert.doesNotMatch(analysisPanel, /display: 'flex'/)
})

test('대응 카드는 안정 ID와 접근성 상태를 사용한다', () => {
  const source = readFileSync(resolve(process.cwd(), 'app/page.tsx'), 'utf8')

  assert.match(source, /key=\{action\.action_id\}/)
  assert.match(source, /aria-expanded=\{expandedActionIds\.has\(action\.action_id\)\}/)
  assert.match(source, /aria-controls=\{`action-details-\$\{action\.action_id\}`\}/)
  assert.doesNotMatch(source, /신고·상담이 필요할 때/)
  assert.match(source, /공식 신고·상담 경로/)
  assert.match(source, /actionNumber\(action\)/)
  assert.doesNotMatch(source, /먼저 해야 할 일: 추가 피해 차단/)
  assert.doesNotMatch(source, /대응 순서/)
})

test('유사 사례가 없을 때 별도의 대응 방안 안내를 덧붙이지 않는다', () => {
  const source = readFileSync(resolve(process.cwd(), 'app/page.tsx'), 'utf8')

  assert.match(source, /입력한 정보와 충분히 가까운 공식 사례가 없어요\./)
  assert.doesNotMatch(source, /그래도 피해가 의심되면 아래 대응 방안을 확인해주세요\./)
})

test('공식 근거는 기본으로 접힌 접근 가능한 토글 안에 표시한다', () => {
  const source = readFileSync(resolve(process.cwd(), 'app/page.tsx'), 'utf8')

  assert.match(source, /<details[\s\S]*<summary[^>]*>\s*공식 근거 보기\s*<\/summary>/)
  assert.match(source, /공식 근거 링크를 불러오지 못했어요/)
})

test('분석 오류 화면은 공통 안전 안내임을 명시한다', () => {
  const source = readFileSync(resolve(process.cwd(), 'app/page.tsx'), 'utf8')

  assert.match(source, /분석을 완료하지 못했어요/)
  assert.match(source, /개인화된 분석 결과가 아닌 공통 안전 안내/)
})
