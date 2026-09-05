import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

const panelSource = readFileSync(
  new URL('../components/RegistrationPanel.tsx', import.meta.url),
  'utf8',
)
const ecrmFileSource = readFileSync(
  new URL('../lib/ecrm-draft-files.ts', import.meta.url),
  'utf8',
)
const resultsDashboardSource = readFileSync(
  new URL('../app/design-preview/ResultsDashboard.tsx', import.meta.url),
  'utf8',
)
const preparationGuideSource = readFileSync(
  new URL('../lib/report-preparation.ts', import.meta.url),
  'utf8',
)

test('민간 더치트 안내를 제거하고 경찰민원24 신고이력 조회로 대체한다', () => {
  assert.doesNotMatch(panelSource, /더치트|THECHEAT/)
  assert.match(panelSource, /경찰민원24 사이버 사기 피해신고 이력조회/)
  assert.match(panelSource, /cvlcptId=MW-806/)
  assert.match(panelSource, /최근 3개월 동안 3회 이상 경찰에 신고/)
  assert.match(panelSource, /조회 결과가 없더라도 안전하다는 뜻은 아닙니다/)
})

test('ECRM 초안 생성이 공식 사이트 이동보다 먼저 배치된다', () => {
  const draftStart = panelSource.indexOf('aria-labelledby="draft-title"')
  const officialSitesStart = panelSource.indexOf('aria-labelledby="official-sites-title"')

  assert.ok(draftStart >= 0)
  assert.ok(officialSitesStart >= 0)
  assert.ok(draftStart < officialSitesStart)
})

test('ECRM 준비물·기타 첨부·방문 절차를 명확히 안내한다', () => {
  assert.match(panelSource, /사용 가능한 신분증을 가지고 있어요/)
  assert.match(panelSource, /주민등록증, 운전면허증, 외국인등록증, 여권, 주민등록등본/)
  assert.match(panelSource, /공통·카카오페이·토스별 방법/)
  assert.doesNotMatch(panelSource, /증거자료 준비 체크리스트/)
  assert.match(panelSource, /1MB 이하의 PNG·JPG·JPEG·BMP/)
  assert.match(panelSource, /증거자료는 최대 70개/)
  assert.match(panelSource, /③ 기타 첨부\(게시물 등\)/)
  assert.match(panelSource, /원칙적으로 경찰서에 직접 방문/)
  assert.match(panelSource, /조건을 충족한 다중피해 사이버사기/)
  assert.match(panelSource, /ECRM 첨부용 JPG 다운로드/)
  assert.match(panelSource, /보관·출력용 PDF 다운로드/)
  assert.match(panelSource, /PDF는 ECRM에 첨부하지 마세요/)
  assert.match(ecrmFileSource, /import\('pdf-lib'\)/)
})

test('새 신고 도우미는 기관별 준비자료와 ECRM JPG 생성을 제공한다', () => {
  assert.match(resultsDashboardSource, /ReportPreparationCard/)
  assert.doesNotMatch(resultsDashboardSource, /EvidencePicker/)
  assert.match(resultsDashboardSource, /KISA 신고 화면에서 직접 첨부/)
  assert.match(resultsDashboardSource, /이 유형에서 꼭 준비할 자료/)
  assert.match(preparationGuideSource, /KISA_PRIVACY/)
  assert.match(preparationGuideSource, /KISA_SECURITY/)
  assert.match(preparationGuideSource, /VOICE_PHISHING_1394/)
  assert.match(preparationGuideSource, /required:/)
  assert.match(resultsDashboardSource, /ECRM 증거자료 JPG 만들기/)
  assert.match(resultsDashboardSource, /createEcrmDraftImages/)
  assert.match(resultsDashboardSource, /③ 기타 첨부/)
  assert.match(resultsDashboardSource, /공식 신고 화면 열기 ↗/)
})

test('기관별 신고 도우미는 유형·질문·준비물·복사·공식 링크를 순서대로 제공한다', () => {
  const flowOrder = [
    resultsDashboardSource.indexOf('1. {typeLabel} 최종 확인'),
    resultsDashboardSource.indexOf('2. 신고 전 사실 확인'),
    resultsDashboardSource.indexOf('3. 이 유형에서 꼭 준비할 자료'),
    resultsDashboardSource.indexOf('상황 요약 복사'),
    resultsDashboardSource.indexOf('공식 신고 화면 열기 ↗'),
  ]

  assert.match(resultsDashboardSource, /ReportPreparationCard/)
  assert.match(resultsDashboardSource, /추천 ECRM 범죄유형을 확인하세요/)
  assert.match(resultsDashboardSource, /이 유형에서 확인할 핵심 질문/)
  assert.match(resultsDashboardSource, /이 유형에서 꼭 준비할 자료/)
  assert.ok(flowOrder.every((value, index) => value >= 0 && (index === 0 || value > flowOrder[index - 1])))
})

test('전화번호는 OCR 후보 불러오기와 직접 입력을 구분한다', () => {
  assert.match(panelSource, /OCR에서 불러오기/)
  assert.match(panelSource, /직접 입력하기/)
  assert.match(panelSource, /상대방 번호를 직접 선택/)
  assert.match(panelSource, /피해자 본인이 아닌 상대방 번호인지/)
})

test('보이스피싱과 일반사건을 경찰민원24 공식 경로로 연결한다', () => {
  assert.match(panelSource, /cvlcptId=MW-096/)
  assert.match(panelSource, /epeople\/crimDclr\.do/)
  assert.match(panelSource, /경찰민원콜센터 182/)
  assert.match(panelSource, /보이스피싱 신고 안내/)
  assert.match(panelSource, /경찰민원24 일반범죄 신고/)
})
