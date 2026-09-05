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
const registrationStylesSource = readFileSync(
  new URL('../components/RouteRegistrationPanel.module.css', import.meta.url),
  'utf8',
)
const pageSource = readFileSync(
  new URL('../app/page.tsx', import.meta.url),
  'utf8',
)
const dashboardSource = readFileSync(
  new URL('../app/design-preview/ResultsDashboard.tsx', import.meta.url),
  'utf8',
)

test('지급정지 경로는 신고 탭에서 숨기고 긴급 조치는 유지한다', () => {
  assert.match(panelSource, /HIDDEN_REGISTRATION_ROUTE_IDS/)
  assert.doesNotMatch(panelSource, /IMMEDIATE_ROUTE_IDS = new Set<RouteId>\(\['FINANCIAL_PAYMENT_STOP'/)
  assert.match(panelSource, /VOICE_PHISHING_1394/)
  assert.match(panelSource, /지금 바로 해야 할 조치/)
  assert.match(panelSource, /신고·상담 가능한 기관/)
  assert.match(registrationPanelSource, /HIDDEN_REGISTRATION_ROUTE_IDS/)
  assert.match(registrationPanelSource, /visibleRoutes/)
  assert.doesNotMatch(registrationPanelSource, /activeRoute\?\.route_id === 'FINANCIAL_PAYMENT_STOP'/)
})

test('추천되지 않은 경로도 직접 선택하고 기관별 초안을 복사할 수 있다', () => {
  assert.match(panelSource, /직접 선택 가능/)
  assert.match(panelSource, /aria-pressed=\{selected\}/)
  assert.match(panelSource, /초안 복사/)
  assert.match(panelSource, /officialActionLabel/)
})

test('분석에서 선택한 경로가 등록 탭의 기관별 자료 화면으로 연결된다', () => {
  assert.match(pageSource, /registrationRouteId/)
  assert.match(pageSource, /<RouteRegistrationPanel/)
  assert.match(pageSource, /onOpenReportDraft=\{routeId => routeId \? openRegistrationRoute\(routeId\) : openReportDraft\(\)\}/)
  assert.match(pageSource, /<RegistrationPanel/)
  assert.match(dashboardSource, /onOpenReportDraft: \(routeId\?\: RouteId\) => void/)
  assert.match(dashboardSource, /onClick=\{\(\) => onOpenReportDraft\(activeDraft\.route_id\)\}/)
  assert.match(registrationPanelSource, /route\.label/)
  assert.match(registrationPanelSource, /OCR·CaseFacts에서 확인된 값은 자동으로 채웠습니다/)
  assert.match(registrationPanelSource, /ECRM[\s\S]*ecrmContent/)
})

test('경로 등록 탭은 현재 선택 해제와 유지 선택 색상 상태를 구분한다', () => {
  assert.match(pageSource, /isCurrentSelection/)
  assert.match(pageSource, /setRegistrationRouteId\(null\)/)
  assert.match(registrationPanelSource, /routeTabCurrent/)
  assert.match(registrationPanelSource, /routeTabRetained/)
  assert.match(registrationPanelSource, /현재 경로를 다시 누르면 선택을 해제할 수 있습니다/)
  assert.match(registrationPanelSource, /recommendationBadge/)
})

test('1394 경로가 계단식 사용자 선택 화면을 제공한다', () => {
  assert.match(registrationPanelSource, /VoicePhishing1394DraftEditor/)
  assert.match(registrationPanelSource, /연락처 확인·전화하기/)
  assert.match(registrationPanelSource, /어떤 방식으로 접촉했나요/)
  assert.match(registrationPanelSource, /의심 전화번호를 선택해주세요/)
  assert.doesNotMatch(registrationPanelSource, /BankLogo/)
})

test('KISA 신고 화면은 선택형 항목과 공식 화면 직접 첨부 안내를 제공한다', () => {
  assert.match(registrationPanelSource, /KisaPrivacyDraftEditor/)
  assert.match(registrationPanelSource, /KisaSecurityDraftEditor/)
  assert.match(registrationPanelSource, /KisaCallerIdDraftEditor/)
  assert.match(registrationPanelSource, /KisaSpamDraftEditor/)
  assert.match(registrationPanelSource, /type="datetime-local"/)
  assert.doesNotMatch(registrationPanelSource, /<EvidencePicker/)
  assert.match(registrationPanelSource, /KISA 신고 화면에서 직접 첨부해주세요/)
  assert.match(registrationPanelSource, /ConfirmedOutlineDraft/)
  assert.match(registrationPanelSource, /RouteEvidenceDisclosure/)
  assert.match(panelSource, /RouteEvidenceDisclosure/)
  assert.match(registrationStylesSource, /evidenceGuidance/)
})
