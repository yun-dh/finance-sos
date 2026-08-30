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

test('피해 등록 탭이 열리면 분석 결과 패널은 숨겨진다', () => {
  const source = readFileSync(resolve(process.cwd(), 'app/page.tsx'), 'utf8')
  const panelStart = source.indexOf('id="result-panel-analysis"')
  const analysisPanel = source.slice(panelStart, source.indexOf('\n        >', panelStart))

  assert.match(analysisPanel, /hidden=\{situation === 'victimized' && activeTab !== 'analysis'\}/)
  assert.doesNotMatch(analysisPanel, /display: 'flex'/)
})

test('대응 카드는 안정 ID와 접근성 상태를 사용한다', () => {
  const source = readFileSync(resolve(process.cwd(), 'app/page.tsx'), 'utf8')

  assert.match(source, /key=\{action\.action_id\}/)
  assert.match(source, /aria-expanded=\{expandedActionIds\.has\(action\.action_id\)\}/)
  assert.match(source, /aria-controls=\{`action-details-\$\{action\.action_id\}`\}/)
  assert.match(source, /가장 먼저/)
  assert.match(source, /바로 이어서/)
  assert.match(source, /확인·준비/)
})

test('분석 오류 화면은 공통 안전 안내임을 명시한다', () => {
  const source = readFileSync(resolve(process.cwd(), 'app/page.tsx'), 'utf8')

  assert.match(source, /분석을 완료하지 못했어요/)
  assert.match(source, /개인화된 분석 결과가 아닌 공통 안전 안내/)
})
