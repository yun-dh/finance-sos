import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

const panelSource = readFileSync(
  new URL('../components/RoutingPanel.tsx', import.meta.url),
  'utf8',
)
const registrationPanelSource = readFileSync(
  new URL('../components/RouteRegistrationPanel.tsx', import.meta.url),
  'utf8',
)
const pageSource = readFileSync(
  new URL('../app/page.tsx', import.meta.url),
  'utf8',
)

test('멀티 라우팅 결과는 긴급 조치와 기관 경로를 나눠 보여준다', () => {
  assert.match(panelSource, /FINANCIAL_PAYMENT_STOP/)
  assert.match(panelSource, /VOICE_PHISHING_1394/)
  assert.match(panelSource, /지금 바로 해야 할 조치/)
  assert.match(panelSource, /신고·상담 가능한 기관/)
})

test('추천되지 않은 경로도 직접 선택하고 기관별 초안을 복사할 수 있다', () => {
  assert.match(panelSource, /직접 선택 가능/)
  assert.match(panelSource, /aria-pressed=\{selected\}/)
  assert.match(panelSource, /초안 복사/)
  assert.match(panelSource, /공식 화면 열기/)
})

test('분석에서 선택한 경로가 등록 탭의 기관별 자료 화면으로 연결된다', () => {
  assert.match(pageSource, /registrationRouteId/)
  assert.match(pageSource, /<RouteRegistrationPanel/)
  assert.match(pageSource, /onOpenRegistration=\{openRegistrationRoute\}/)
  assert.match(pageSource, /<RegistrationPanel/)
  assert.match(registrationPanelSource, /route\.label/)
  assert.match(registrationPanelSource, /OCR·CaseFacts에서 확인된 값은 자동으로 채웠습니다/)
  assert.match(registrationPanelSource, /ECRM[\s\S]*ecrmContent/)
})
