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
  assert.match(panelSource, /공식 신고·상담 화면 열기/)
})

test('분석에서 선택한 경로가 등록 탭의 기관별 자료 화면으로 연결된다', () => {
  assert.match(pageSource, /registrationRouteId/)
  assert.match(pageSource, /<RouteRegistrationPanel/)
  assert.match(pageSource, /<RegistrationPanel/)
  assert.match(registrationPanelSource, /route\.label/)
  assert.match(registrationPanelSource, /OCR·CaseFacts에서 확인된 값은 자동으로 채웠습니다/)
  assert.match(registrationPanelSource, /ECRM[\s\S]*ecrmContent/)
})

test('결과 화면은 별도 신고·상담 박스 없이 대응 카드의 공식 경로를 사용한다', () => {
  assert.doesNotMatch(pageSource, /import RoutingPanel/)
  assert.doesNotMatch(pageSource, /<RoutingPanel/)
  assert.doesNotMatch(pageSource, /신고·상담이 필요할 때/)
  assert.doesNotMatch(pageSource, /getRecommendedActionContacts/)
  assert.match(pageSource, /공식 신고·상담 경로/)
  assert.match(pageSource, /getRecommendedRouteIds/)
  assert.doesNotMatch(pageSource, /routes\.filter\(route => route\.applicable\)/)
})

test('신고 초안 화면은 추천 경로에만 추천 배지를 표시한다', () => {
  assert.match(registrationPanelSource, /recommendedRouteIds\.has\(route\.route_id\) &&/)
  assert.match(registrationPanelSource, />추천<\/span>/)
  assert.doesNotMatch(registrationPanelSource, /styles\.directBadge/)
  assert.doesNotMatch(registrationPanelSource, /route\.applicable \? '추천' : '직접 선택'/)
  assert.match(registrationPanelSource, /recommendationBadge/)
})

test('경로를 바꿔도 각 신고 초안 에디터를 유지 마운트한다', () => {
  assert.match(registrationPanelSource, /경로를 바꿔도 입력한 내용은 유지됩니다/)
  assert.match(registrationPanelSource, /hidden=\{activeRoute\?\.route_id !== 'FINANCIAL_PAYMENT_STOP'\}/)
  assert.match(registrationPanelSource, /hidden=\{activeRoute\?\.route_id !== 'VOICE_PHISHING_1394'\}/)
  assert.match(registrationPanelSource, /hidden=\{activeRoute\?\.route_id !== 'KISA_PRIVACY'\}/)
  assert.match(registrationPanelSource, /hidden=\{activeRoute\?\.route_id !== 'KISA_SECURITY'\}/)
  assert.match(registrationPanelSource, /hidden=\{activeRoute\?\.route_id !== 'KISA_CALLER_ID_SPOOFING'\}/)
  assert.match(registrationPanelSource, /hidden=\{activeRoute\?\.route_id !== 'KISA_SPAM'\}/)
})

test('대응 방안은 제목 없이 번호가 있는 행동과 조건부 신고 추천을 보여준다', () => {
  assert.match(pageSource, /actionNumber\(action\)/)
  assert.match(pageSource, /공식 신고·상담 경로/)
  assert.match(pageSource, /contact\.role/)
  assert.doesNotMatch(pageSource, /먼저 해야 할 일: 추가 피해 차단/)
  assert.doesNotMatch(pageSource, /대응 순서/)
})

test('보조 대응 카드도 공식 경로 전체를 먼저 보여주고 상세 확장에서 중복하지 않는다', () => {
  assert.match(pageSource, /const renderActionDetails = \(action: AnalysisAction, includeContact = true\)/)
  assert.match(pageSource, /\{renderContact\(action\)\}/)
  assert.match(pageSource, /\{renderActionDetails\(action, false\)\}/)
})

test('경로 등록 탭은 현재 선택 해제와 유지 선택 색상 상태를 구분한다', () => {
  assert.match(pageSource, /isCurrentSelection/)
  assert.match(pageSource, /setRegistrationRouteId\(null\)/)
  assert.match(registrationPanelSource, /routeTabCurrent/)
  assert.match(registrationPanelSource, /routeTabRetained/)
  assert.match(registrationPanelSource, /현재 보고 있는 경로를 다시 누르면 선택을 해제할 수 있습니다/)
  assert.match(registrationPanelSource, /recommendationBadge/)
})

test('금융회사와 1394 경로가 계단식 사용자 선택 화면을 제공한다', () => {
  assert.match(registrationPanelSource, /FinancePaymentStopDraftEditor/)
  assert.match(registrationPanelSource, /VoicePhishing1394DraftEditor/)
  assert.match(registrationPanelSource, /송금 여부를 먼저 확인해주세요/)
  assert.match(registrationPanelSource, /계좌번호 형식으로 후보 다시 확인/)
  assert.match(registrationPanelSource, /연락처 확인·전화하기/)
  assert.match(registrationPanelSource, /수취인 이름을 선택해주세요/)
  assert.match(registrationPanelSource, /어떤 방식으로 접촉했나요/)
  assert.match(registrationPanelSource, /의심 전화번호를 선택해주세요/)
})

test('KISA 신고 화면은 선택형 날짜·하위 항목·이미지 미리보기 입력을 제공한다', () => {
  assert.match(registrationPanelSource, /KisaPrivacyDraftEditor/)
  assert.match(registrationPanelSource, /KisaSecurityDraftEditor/)
  assert.match(registrationPanelSource, /KisaCallerIdDraftEditor/)
  assert.match(registrationPanelSource, /KisaSpamDraftEditor/)
  assert.match(registrationPanelSource, /type="datetime-local"/)
  assert.match(registrationPanelSource, /기존 OCR 사진 다시 사용/)
  assert.match(registrationStylesSource, /object-fit: contain/)
})
