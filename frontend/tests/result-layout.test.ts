import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import test from 'node:test'

test('구형 신고 안내·유사 수법 블록을 제거하고 외부 조회를 한눈에 보기 사례 아래로 이동한다', () => {
  const pageSource = readFileSync(resolve(process.cwd(), 'app/page.tsx'), 'utf8')
  const dashboardSource = readFileSync(resolve(process.cwd(), 'app/design-preview/ResultsDashboard.tsx'), 'utf8')

  assert.doesNotMatch(pageSource, /비슷한 사기 수법과 사례/)
  assert.doesNotMatch(pageSource, /<RoutingPanel/)
  assert.match(pageSource, /externalLookupContent=/)
  assert.match(pageSource, /embedded/)
  assert.match(dashboardSource, /02 · OFFICIAL CASES/)
  assert.match(dashboardSource, /\{externalLookupContent\}/)
})

test('대응 방안 탭과 요약 행동 패널을 제거하고 남은 탭만 유지한다', () => {
  const source = readFileSync(resolve(process.cwd(), 'app/design-preview/ResultsDashboard.tsx'), 'utf8')

  assert.match(source, /type Tab = 'summary' \| 'report'/)
  assert.doesNotMatch(source, /tab === 'actions'/)
  assert.doesNotMatch(source, /RESPONSE PLAN/)
  assert.doesNotMatch(source, /actionPanel/)
  assert.doesNotMatch(source, /styles\.draftTabs/)
  assert.match(source, /routeRecommendation/)
  assert.match(source, /otherRoutesDetails/)
  assert.match(source, /ReportPreparationCard/)
  assert.match(source, /공식 ECRM 세부유형 후보/)
  assert.match(source, /한눈에 보기/)
  assert.match(source, /신고 도우미/)
})

test('요약 화면은 대응 순서를 먼저 보여주고 위험 신호 설명을 이어서 보여준다', () => {
  const source = readFileSync(resolve(process.cwd(), 'app/design-preview/ResultsDashboard.tsx'), 'utf8')

  assert.ok(source.indexOf('01 · RESPONSE ORDER') < source.indexOf('02 · WHY THIS RESULT'))
  assert.match(source, /signalSection/)
  assert.match(source, /가장 먼저/)
  assert.match(source, /확인·준비/)
})

test('신고 초안 작성 화면이 열리면 분석 결과 패널은 숨겨진다', () => {
  const source = readFileSync(resolve(process.cwd(), 'app/page.tsx'), 'utf8')
  const panelStart = source.indexOf('id="result-panel-analysis"')
  const analysisPanel = source.slice(panelStart, source.indexOf('\n        >', panelStart))

  assert.match(analysisPanel, /hidden=\{true\}/)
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
