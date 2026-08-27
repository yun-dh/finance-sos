import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import test from 'node:test'

test('결과 화면은 행동과 대응 안내를 외부 조회·사례보다 먼저 배치한다', () => {
  const source = readFileSync(resolve(process.cwd(), 'app/page.tsx'), 'utf8')
  const orderEntries = [
    'summary: 1',
    'immediate: 2',
    'response: 3',
    'externalLookup: 4',
    'similarCases: 5',
  ]
  const positions = orderEntries.map(entry => source.indexOf(entry))

  assert.ok(positions.every(position => position >= 0))
  assert.deepEqual([...positions].sort((a, b) => a - b), positions)
  assert.match(source, /order: RESULT_SECTION_ORDER\.immediate/)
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
