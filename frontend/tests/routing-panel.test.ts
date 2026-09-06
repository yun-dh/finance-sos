import assert from 'node:assert/strict'
import { existsSync, readFileSync } from 'node:fs'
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
const kisaFormSource = readFileSync(
  new URL('../components/KisaPrivacyForm.tsx', import.meta.url),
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

test('신고 초안 화면은 피해구제에 활용할 수 있는 두 경로만 유지 마운트한다', () => {
  assert.doesNotMatch(registrationPanelSource, /확인할 신고 경로를 선택하세요/)
  assert.match(registrationPanelSource, /ONLINE_SUBMISSION_ROUTE_IDS/)
  assert.match(registrationPanelSource, /hidden=\{!summaryOpen && activeRoute\?\.route_id !== 'ECRM'\}/)
  assert.match(registrationPanelSource, /hidden=\{summaryOpen \|\| activeRoute\?\.route_id !== 'KISA_PRIVACY'\}/)
  assert.doesNotMatch(registrationPanelSource, /hidden=\{activeRoute\?\.route_id !== 'KISA_SPAM'\}/)
  assert.doesNotMatch(registrationPanelSource, /hidden=\{activeRoute\?\.route_id !== 'FINANCIAL_PAYMENT_STOP'\}/)
  assert.doesNotMatch(registrationPanelSource, /hidden=\{activeRoute\?\.route_id !== 'VOICE_PHISHING_1394'\}/)
  assert.doesNotMatch(registrationPanelSource, /hidden=\{activeRoute\?\.route_id !== 'KISA_SECURITY'\}/)
  assert.doesNotMatch(registrationPanelSource, /hidden=\{activeRoute\?\.route_id !== 'KISA_CALLER_ID_SPOOFING'\}/)
})

test('KISA 개인정보침해 경로는 연령별 별도 사건으로 나누지 않고 공식 화면에서 선택하도록 안내한다', () => {
  assert.match(registrationPanelSource, /만 14세 미만은 법정대리인과 함께 신청/)
  assert.match(registrationPanelSource, /공식 화면에서 연령에 맞는 신청을 선택/)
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

test('경로 등록 탭은 한 번에 하나의 현재 경로만 표시한다', () => {
  assert.match(pageSource, /setSelectedRouteIds\(new Set\(\[routeId\]\)\)/)
  assert.doesNotMatch(pageSource, /isCurrentSelection/)
  assert.doesNotMatch(pageSource, /setRegistrationRouteId\(null\)/)
  assert.match(registrationPanelSource, /routeTabCurrent/)
  assert.doesNotMatch(registrationPanelSource, /routeTabRetained/)
  assert.doesNotMatch(registrationPanelSource, /현재 보고 있는 경로를 다시 누르면 선택을 해제할 수 있습니다/)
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

test('KISA 개인정보침해 신고 화면은 날짜·하위 항목·이미지 미리보기 입력을 제공한다', () => {
  assert.match(registrationPanelSource, /KisaPrivacyDraftEditor/)
  assert.doesNotMatch(registrationPanelSource, /KisaSpamDraftEditor/)
  assert.match(registrationPanelSource, /type="datetime-local"/)
  assert.match(registrationPanelSource, /기존 OCR 사진 다시 사용/)
  assert.match(registrationStylesSource, /object-fit: contain/)
})

test('KISA 개인정보침해 초안은 편집 가능한 파일 저장을 제공한다', () => {
  assert.match(kisaFormSource, /KISA 신고서 작성/)
  assert.match(registrationPanelSource, /개인정보처리자로부터 개인정보 권리나 이익을 침해받은 당사자/)
  assert.match(registrationPanelSource, /공식 양식을 대신하지 않는 참고용 초안/)
})

test('KISA 초안은 공식 신고서의 신고인·피신고인·육하원칙 항목을 제공한다', () => {
  assert.match(kisaFormSource, /KISA 신고서 작성/)
  assert.match(kisaFormSource, /신고인 성명/)
  assert.match(kisaFormSource, /신고인 전화번호/)
  assert.match(kisaFormSource, /신고인 전자우편/)
  assert.match(kisaFormSource, /피신고인 성명 또는 기관명/)
  assert.match(kisaFormSource, /피신고인 대표자명/)
  assert.match(kisaFormSource, /누구인가요/)
  assert.match(kisaFormSource, /언제 발생한 일인가요/)
  assert.match(kisaFormSource, /어디서 발생한 일인가요/)
  assert.match(kisaFormSource, /무슨 권리나 이익을 침해받았나요/)
  assert.match(kisaFormSource, /어떻게 요구하였나요/)
  assert.match(kisaFormSource, /신고하게 된 경위는 무엇인가요/)
  assert.match(kisaFormSource, /피신고인의 대응 또는 조치/)
  assert.match(kisaFormSource, /타기관 신고 또는 신청 여부/)
})

test('KISA Word와 PDF는 동일한 공식 DOCX 원본을 사용한다', () => {
  assert.equal(existsSync(new URL('../public/forms/kisa-privacy-complaint-template.docx', import.meta.url)), true)
  assert.match(kisaFormSource, /forms\/kisa-privacy-complaint-template\.docx/)
  assert.doesNotMatch(kisaFormSource, /KISA 공식 신고서/)
  assert.match(kisaFormSource, /위임장 작성/)
  assert.doesNotMatch(kisaFormSource, /신고인 서명 이미지/)
  assert.doesNotMatch(kisaFormSource, /signatureFile/)
  assert.match(kisaFormSource, /Word로 저장/)
  assert.doesNotMatch(kisaFormSource, /KISA 신고서 참고용 PDF 저장/)
})

test('KISA PDF는 작성한 공식 Word 문서를 서버에서 변환해 저장한다', () => {
  assert.match(kisaFormSource, /createEditableDocx\(state\)/)
  assert.match(kisaFormSource, /convertDocxToPdf\(docx\)/)
  assert.doesNotMatch(kisaFormSource, /async function createOfficialPdf/)
  assert.doesNotMatch(kisaFormSource, /forms\/kisa-privacy-complaint\.pdf/)
})

test('KISA 초안은 공식 양식에 없는 현재 조치·노출 정보·증거자료 입력을 요구하지 않는다', () => {
  assert.doesNotMatch(kisaFormSource, /현재 조치/)
  assert.doesNotMatch(kisaFormSource, /노출 정보/)
  assert.doesNotMatch(kisaFormSource, /EvidencePicker/)
})

test('KISA 선택 항목의 체크박스는 설명 오른쪽에 배치한다', () => {
  assert.match(kisaFormSource, /className=\{styles\.checkRow\}/)
  assert.match(kisaFormSource, /className=\{styles\.checkInput\}/)
  assert.match(registrationStylesSource, /\.checkRow[\s\S]*justify-content: space-between/)
  assert.match(registrationStylesSource, /\.checkRow[\s\S]*grid-template-columns: minmax\(0, 1fr\) auto/)
  assert.match(registrationStylesSource, /\.checkInput[\s\S]*grid-column: 2/)
  assert.match(registrationStylesSource, /\.checkInput[\s\S]*width: 23px[\s\S]*height: 23px[\s\S]*transform: scale\(1\.304\)/)
  assert.match(registrationStylesSource, /\.checkInput[\s\S]*accent-color: #1b4fd8/)
  assert.doesNotMatch(registrationStylesSource, /\.checkInput:checked::after/)
})

test('KISA 신고서의 빈 항목은 질문·OCR 기반 AI 초안으로만 보완한다', () => {
  assert.match(kisaFormSource, /requestReportDraft/)
  assert.match(kisaFormSource, /AI 초안/)
  assert.match(kisaFormSource, /기존에 입력한 내용은 덮어쓰지 않습니다/)
  assert.match(kisaFormSource, /phone: ''/)
  assert.match(kisaFormSource, /email: ''/)
  assert.match(kisaFormSource, /additionalInfo: \{\}/)
  assert.doesNotMatch(kisaFormSource, /additionalInfo: \{ description: analysis\?\.display_ocr_text/)
})

test('KISA 편집 파일 저장 버튼은 입력 영역 아래에 배치한다', () => {
  const headerButton = kisaFormSource.indexOf('Word로 저장')
  const bottomActions = kisaFormSource.indexOf('증빙자료는 공식 신고 화면')
  assert.ok(bottomActions >= 0)
  assert.ok(headerButton > bottomActions)
})

test('KISA 하단 작업 영역은 PDF 저장과 신고 화면 열기만 제공한다', () => {
  assert.doesNotMatch(kisaFormSource, /공식 양식 출처 확인/)
  assert.match(kisaFormSource, /Word로 저장 \(\.docx\)[\s\S]*PDF로 저장[\s\S]*KISA 신고 화면 열기/)
  assert.doesNotMatch(kisaFormSource, /한글에서 편집|한글용 파일/)
})

test('KISA 편집 문서는 실제 DOCX 형식으로 생성하고 RTF나 가짜 DOC 확장자를 사용하지 않는다', () => {
  assert.match(kisaFormSource, /import\('docxtemplater'\)/)
  assert.match(kisaFormSource, /import\('pizzip'\)/)
  assert.match(kisaFormSource, /kisa-privacy-complaint-template\.docx/)
  assert.match(kisaFormSource, /\.docx`/)
  assert.doesNotMatch(kisaFormSource, /application\/rtf|\.rtf`|\.doc`/)
})

test('KISA Word 문서는 공식 신고서와 유사한 표 구조로 생성한다', () => {
  assert.match(kisaFormSource, /new Docxtemplater/)
  assert.match(kisaFormSource, /complainantName[\s\S]*respondentName[\s\S]*reason/)
})

test('KISA PDF는 좌표 기반 덧쓰기를 사용하지 않는다', () => {
  assert.doesNotMatch(kisaFormSource, /drawRectangle/)
  assert.doesNotMatch(kisaFormSource, /textImage/)
  assert.doesNotMatch(kisaFormSource, /removePage/)
})

test('KISA 하단 두 버튼은 같은 가로 영역을 채우고 좁은 화면에서는 세로로 쌓인다', () => {
  assert.match(kisaFormSource, /kisaFooterActions/)
  assert.match(kisaFormSource, /kisaFooterAction/)
  assert.match(registrationStylesSource, /\.kisaFooterAction[\s\S]*flex: 1 1 0/)
  assert.match(registrationStylesSource, /\.kisaFooterAction[\s\S]*min-height: 46px/)
  assert.match(registrationStylesSource, /\.kisaFooterActions \{ flex-direction: column; \}/)
})

test('KISA PDF 저장은 미입력 항목이 있어도 실행할 수 있다', () => {
  assert.doesNotMatch(kisaFormSource, /필수 항목과 서명 이미지를 모두 입력한 뒤 PDF를 저장해주세요/)
  assert.match(kisaFormSource, /const download = async \(\) => \{[\s\S]*setPdfState\('loading'\)/)
})

test('KISA 긴 입력란은 내부 스크롤 대신 내용에 맞게 높이가 늘어난다', () => {
  assert.match(kisaFormSource, /data-auto-grow/)
  assert.match(kisaFormSource, /scrollHeight/)
  assert.match(registrationStylesSource, /\.autoGrowTextarea[\s\S]*overflow: hidden/)
})
