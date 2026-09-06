import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

const panelSource = readFileSync(
  new URL('../components/RegistrationPanel.tsx', import.meta.url),
  'utf8',
)
const pageSource = readFileSync(
  new URL('../app/page.tsx', import.meta.url),
  'utf8',
)

test('민간 더치트 안내를 제거하고 경찰민원24 신고이력 조회로 대체한다', () => {
  assert.doesNotMatch(panelSource, /더치트|THECHEAT/)
  assert.doesNotMatch(panelSource, /경찰민원24 사이버 사기 피해신고 이력조회/)
})

test('ECRM 초안 생성이 공식 사이트 이동보다 먼저 배치된다', () => {
  const draftStart = panelSource.indexOf('aria-labelledby="draft-title"')
  const officialSitesStart = panelSource.indexOf('aria-labelledby="official-sites-title"')

  assert.ok(draftStart >= 0)
  assert.ok(officialSitesStart >= 0)
  assert.ok(draftStart < officialSitesStart)
})

test('ECRM 준비물은 체크 없이 간단한 목록과 접힌 첨부 조건으로 안내한다', () => {
  assert.doesNotMatch(panelSource, /사용 가능한 신분증을 가지고 있어요/)
  assert.match(panelSource, /주민등록증, 운전면허증, 외국인등록증, 여권, 주민등록등본/)
  assert.match(panelSource, /이체·결제 내역/)
  assert.match(panelSource, /대화 내역/)
  assert.match(panelSource, /게시물·상세 URL/)
  assert.match(panelSource, /상대방 계좌·닉네임·전화번호/)
  assert.match(panelSource, /<details className={styles\.uploadRules}>/)
  assert.match(panelSource, /1MB 이하의 PNG·JPG·JPEG·BMP/)
  assert.match(panelSource, /증거자료는 최대 70개/)
  assert.match(panelSource, /원칙적으로 경찰서에 직접 방문/)
})

test('공식 ECRM 분류는 Luna 추천을 사용하고 직접 선택 목록은 노출하지 않는다', () => {
  assert.match(pageSource, /requestEcrmCrimeType/)
  assert.doesNotMatch(panelSource, /recommendEcrmCrimeType/)
  assert.match(panelSource, /추천 범죄유형/)
  assert.match(panelSource, /crimeTypeRecommendation\.reason/)
  assert.doesNotMatch(panelSource, /ECRM 세부유형 선택/)
  assert.doesNotMatch(panelSource, /<select/)
})

test('ECRM 유형 요청이 실패해도 결과 화면에는 이용 불가 안내를 전달한다', () => {
  assert.match(pageSource, /ECRM_RECOMMENDATION_UNAVAILABLE/)
  assert.match(pageSource, /crimeTypeResult \?\? ECRM_RECOMMENDATION_UNAVAILABLE/)
  assert.match(panelSource, /추천할 수 없어요/)
})

test('분석 결과는 ECRM 유형 추천까지 끝난 뒤에 표시한다', () => {
  assert.match(pageSource, /Promise\.all\(\[/)
  assert.match(pageSource, /requestEcrmCrimeType\(/)
  assert.match(pageSource, /setEcrmCrimeTypeRecommendation\(crimeTypeResult/)
  assert.match(panelSource, /crimeTypeRecommendation: EcrmCrimeTypeRecommendation/)
  assert.doesNotMatch(panelSource, /유형을 확인하고 있어요/)
})

test('인적사항 안내에 신고자와 상대방 정보를 구분해 안내한다', () => {
  assert.match(panelSource, /신고자 인적사항은 ECRM에서 입력하세요/)
  assert.match(panelSource, /상대방 정보도 준비하세요/)
  assert.match(panelSource, /상대방 이름 또는 업체명/)
  assert.match(panelSource, /사이트·SNS 이름과 상대방 아이디·닉네임/)
  assert.match(panelSource, /대표 URL·상세 URL/)
  assert.match(panelSource, /계좌번호·은행명/)
  assert.match(panelSource, /모르는 항목은 ECRM에서 ‘모름’으로 입력할 수 있어요/)
})

test('피해 진술은 바로 수정하고 복사하거나 Word로 저장한다', () => {
  assert.match(panelSource, /상황 요약 정리/)
  assert.match(panelSource, /신고·상담에 쓸 사실을 정리하세요/)
  assert.match(panelSource, /피해·노출 내용/)
  assert.match(panelSource, /발생·진행 경위/)
  assert.match(panelSource, /현재 상황·필요한 조치/)
  assert.match(panelSource, /신고·상담용 요약 미리보기/)
  assert.match(panelSource, /수정한 내용으로 요약 다시 만들기/)
  assert.doesNotMatch(panelSource, /확인된 정보로 다시 작성/)
  assert.doesNotMatch(panelSource, /육하원칙에 맞춘 내용을 확인하고 수정하세요/)
  assert.match(panelSource, /value={editableDraft}/)
  assert.match(panelSource, /초안 복사/)
  assert.match(panelSource, /Word로 저장/)
  assert.match(panelSource, /\.docx/)
  assert.doesNotMatch(panelSource, /초안 미리보기/)
  assert.doesNotMatch(panelSource, /previewConfirmed/)
  assert.doesNotMatch(panelSource, /createEcrmDraftImages/)
})

test('ECRM 내용입력은 유형별 핵심 질문과 준비물을 제공한다', () => {
  assert.match(panelSource, /실제 ECRM 질문 전체가 아니라/)
  assert.match(panelSource, /이 유형에서 확인할 핵심 질문/)
  assert.match(panelSource, /이 유형에서 꼭 준비할 자료/)
  assert.match(panelSource, /경찰청 ECRM 신고 화면 열기/)
  assert.match(panelSource, /crimeTypeRecommendation\.detail_type \? '5\.' : '4\.'/)
  assert.match(panelSource, /4\. 내용 입력/)
  assert.doesNotMatch(panelSource, /requestEcrmAnswers/)
})

test('피해 사실을 중간 폼에서 중복 입력하지 않고 내용입력 질문에서만 작성한다', () => {
  assert.match(panelSource, /<section hidden className={styles\.section} aria-labelledby="facts-title">/)
  assert.doesNotMatch(panelSource, /id="masking-title"/)
})

test('ECRM 카드도 KISA 카드처럼 섹션 사이에 간격을 둔다', () => {
  const cssSource = readFileSync(
    new URL('../components/RegistrationPanel.module.css', import.meta.url),
    'utf8',
  )
  assert.match(cssSource, /\.panel > div:not\(\[hidden\]\) > \.section/)
  assert.match(cssSource, /margin-bottom: 24px/)
  assert.match(cssSource, /identity-title/)
  assert.match(cssSource, /margin-bottom: 0;/)
  assert.match(cssSource, /\.identityPreparation h4[\s\S]*font-size: 15px/)
})


test('전화번호는 OCR 후보 불러오기와 직접 입력을 구분한다', () => {
  assert.match(panelSource, /OCR에서 불러오기/)
  assert.match(panelSource, /직접 입력하기/)
  assert.match(panelSource, /상대방 번호를 직접 선택/)
  assert.match(panelSource, /피해자 본인이 아닌 상대방 번호인지/)
})

test('ECRM 공식 경로만 신고 화면에 연결한다', () => {
  assert.match(panelSource, /ecrm\.police\.go\.kr\/minwon\/main/)
  assert.match(panelSource, /경찰청 ECRM 신고 화면 열기/)
  assert.match(panelSource, /유형 선택 → 증거 첨부 → 인적사항 → 내용 입력/)
  assert.doesNotMatch(panelSource, /cvlcptId=MW-096/)
  assert.doesNotMatch(panelSource, /epeople\/crimDclr\.do/)
  assert.doesNotMatch(panelSource, /externalLinksEnabled/)
})
