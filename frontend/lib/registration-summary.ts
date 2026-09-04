export type RegistrationAnswers = Record<string, string | string[]>

export interface RegistrationSummary {
  financialLoss: string[]
  exposedInformation: string[]
  requestedActions: string[]
  incidentTiming: string[]
  additionalDemand: string[]
  evidenceChecklist: string[]
}

export interface SensitiveDetection {
  id: 'phone' | 'account' | 'card' | 'resident' | 'email'
  label: string
  count: number
  message: string
}

export interface DamageReportInput {
  phone: string
  email: string
  account: string
  bank: string
  amount: string
  occurredAt: string
  serviceOrPlace: string
  counterpartyIdentity: string
  damageDetails: string
  incidentNarrative: string
  currentSituation: string
  evidenceMaterials: string[]
}

export interface DamageReportDraft {
  text: string
  missingFields: string[]
}

export const EVIDENCE_OPTIONS = [
  '이체확인증·결제내역서·입출금 거래내역',
  '문자·메신저 대화내역',
  '통화내역',
  '거래 게시물·상대방 프로필 캡처',
  '배송·거래 진행 내역',
  '설치 앱·기기 이상 화면 기록',
  '기타 직접 확인한 증거자료',
] as const

const ANSWER_LABELS: Record<string, Record<string, string>> = {
  financial_loss: {
    none: '금전 피해 없음',
    transfer: '계좌이체·송금',
    payment: '카드·간편결제·소액결제',
    cash_or_asset: '현금·상품권·가상자산 전달',
    unknown: '잘 모르겠음',
  },
  exposed_info: {
    contact_basic: '이름·연락처·주소',
    identity_document: '신분증·운전면허증·여권 사진',
    card_details: '카드번호·CVC',
    account_number: '계좌번호',
    credentials: '비밀번호·금융앱 로그인 정보',
    verification_code: '인증번호·OTP·보안카드',
    none: '노출한 정보 없음',
    unknown: '잘 모르겠음',
  },
  requested_action: {
    transfer_or_withdrawal: '송금·계좌이체·현금 인출',
    loan_repayment: '대출금 상환',
    upfront_fee: '공탁금·보증금·수수료·선입금',
    info_or_code: '개인정보·인증번호 입력',
    app_or_remote: '앱 설치·삭제·원격제어',
    secrecy_or_isolation: '통화 유지·주변에 알리지 않기',
    none: '특별한 요구 없음',
    unknown: '잘 모르겠음',
  },
  transaction_timing: {
    today: '오늘 또는 24시간 이내',
    within_week: '일주일 이내',
    earlier: '일주일보다 이전',
    multiple: '여러 차례 발생',
    unknown: '잘 모르겠음',
  },
  additional_demand: {
    yes: '추가 연락 또는 추가 송금·행동 요구가 있었음',
    no: '추가 요구가 없었음',
    unknown: '잘 모르겠음',
  },
  digital_action: {
    link_clicked: '링크를 누름',
    qr_scanned: 'QR코드를 스캔함',
    attachment_opened: '첨부파일을 엶',
    app_downloaded: '앱을 내려받음',
    none: '링크·QR·첨부파일 관련 행동 없음',
    unknown: '잘 모르겠음',
  },
  app_action: {
    installed: '앱을 설치함',
    permission_allowed: '앱 접근 권한을 허용함',
    remote_control: '원격제어·화면공유를 허용함',
    security_app_deleted: '기존 금융·보안 앱을 삭제함',
    not_installed: '앱을 설치하지 않음',
    unknown: '잘 모르겠음',
  },
  trade_status: {
    payment_sent: '거래 대금을 보냄',
    seller_off_platform: '플랫폼 밖 결제를 요구받음',
    delivery_missing: '상품을 받지 못함',
    seller_disappeared: '상대방과 연락이 끊김',
    no_payment: '아직 결제하지 않음',
    unknown: '잘 모르겠음',
  },
}

const SENSITIVE_TOKENS: Array<{
  id: SensitiveDetection['id']
  token: string
  label: string
}> = [
  { id: 'phone', token: '[전화번호]', label: '전화번호 정보' },
  { id: 'account', token: '[계좌번호]', label: '계좌번호 정보' },
  { id: 'card', token: '[카드번호]', label: '카드번호 정보' },
  { id: 'resident', token: '[주민등록번호]', label: '주민등록번호 정보' },
  { id: 'email', token: '[이메일]', label: '이메일 정보' },
]

function valuesFor(answers: RegistrationAnswers, key: string): string[] {
  const value = answers[key]
  if (Array.isArray(value)) return value
  return value ? [value] : []
}

function labelsFor(answers: RegistrationAnswers, key: string): string[] {
  const labels = ANSWER_LABELS[key] ?? {}
  const mapped = [...new Set(valuesFor(answers, key))]
    .map(value => labels[value])
    .filter((value): value is string => Boolean(value))

  return mapped.length > 0 ? mapped : ['확인되지 않음']
}

function hasAnyAnswer(answers: RegistrationAnswers, key: string, expected: string[]): boolean {
  return valuesFor(answers, key).some(value => expected.includes(value))
}

export function createRegistrationSummary(answers: RegistrationAnswers): RegistrationSummary {
  const evidenceChecklist = [
    '상대방과 주고받은 문자·메신저 대화 전체와 통화내역',
    '거래 게시물·상대방 프로필·관련 URL 캡처',
    '상대방의 연락처·계좌번호·프로필을 직접 확인한 기록',
    '피해 경위를 시간순으로 정리한 메모',
  ]

  if (hasAnyAnswer(answers, 'financial_loss', ['transfer', 'payment', 'cash_or_asset'])) {
    evidenceChecklist.splice(1, 0, '이체확인증·결제내역서·입출금 거래내역')
  }
  if (hasAnyAnswer(answers, 'requested_action', ['app_or_remote'])) {
    evidenceChecklist.push('설치한 앱 이름·권한 화면·기기 이상 증상 기록')
  }

  return {
    financialLoss: labelsFor(answers, 'financial_loss'),
    exposedInformation: labelsFor(answers, 'exposed_info'),
    requestedActions: labelsFor(answers, 'requested_action'),
    incidentTiming: labelsFor(answers, 'transaction_timing'),
    additionalDemand: labelsFor(answers, 'additional_demand'),
    evidenceChecklist: [...new Set(evidenceChecklist)],
  }
}

function countOccurrences(text: string, token: string): number {
  let count = 0
  let index = 0

  while ((index = text.indexOf(token, index)) !== -1) {
    count += 1
    index += token.length
  }

  return count
}

export function countMaskedSensitiveData(ocrText = ''): SensitiveDetection[] {
  return SENSITIVE_TOKENS.map(({ id, token, label }) => {
    const count = countOccurrences(ocrText, token)
    return {
      id,
      label,
      count,
      message: `${label} ${count}개가 감지되어 가려졌습니다.`,
    }
  }).filter(item => item.count > 0)
}

function formatKoreanPhoneNumber(digits: string): string {
  if (digits.startsWith('050') && digits.length === 12) {
    return `${digits.slice(0, 4)}-${digits.slice(4, 8)}-${digits.slice(8)}`
  }
  if (digits.startsWith('050') && digits.length === 11) {
    return `${digits.slice(0, 4)}-${digits.slice(4, 7)}-${digits.slice(7)}`
  }
  if (digits.startsWith('02')) {
    return digits.length === 9
      ? `${digits.slice(0, 2)}-${digits.slice(2, 5)}-${digits.slice(5)}`
      : `${digits.slice(0, 2)}-${digits.slice(2, 6)}-${digits.slice(6)}`
  }

  return digits.length === 10
    ? `${digits.slice(0, 3)}-${digits.slice(3, 6)}-${digits.slice(6)}`
    : `${digits.slice(0, 3)}-${digits.slice(3, 7)}-${digits.slice(7)}`
}

export function extractPhoneCandidates(ocrText = ''): string[] {
  const phoneLikePattern = /(?<!\d)(?:\+?8[\s.()-]*2[\s.()-]*1[\s.()-]*[016789](?:[\s.()-]*\d){7,8}|0[\s.()-]*1[\s.()-]*[016789](?:[\s.()-]*\d){7,8}|0[\s.()-]*7[\s.()-]*0(?:[\s.()-]*\d){8}|0[\s.()-]*2(?:[\s.()-]*\d){7,8}|0[\s.()-]*[3-6][\s.()-]*[1-5](?:[\s.()-]*\d){7,8}|0[\s.()-]*5[\s.()-]*0[\s.()-]*[2-8](?:[\s.()-]*\d){7,8}|0[\s.()-]*(?:6[\s.()-]*0|8[\s.()-]*0)(?:[\s.()-]*\d){7,8}|1[568]\d{2}[\s.-]?\d{4})(?!\d)/g
  const digits = new Set<string>()
  for (const match of ocrText.matchAll(phoneLikePattern)) {
    let normalized = match[0].replace(/\D/g, '')
    if (normalized.startsWith('82') && [11, 12].includes(normalized.length)) normalized = `0${normalized.slice(2)}`
    if (normalized.length === 8 && /^(15|16|18)/.test(normalized)) digits.add(normalized)
    else if (normalized.startsWith('02') && [9, 10].includes(normalized.length)) digits.add(normalized)
    else if (normalized.startsWith('050') && [11, 12].includes(normalized.length)) digits.add(normalized)
    else if (normalized.startsWith('070') && normalized.length === 11) digits.add(normalized)
    else if (/^(060|080)/.test(normalized) && [10, 11].includes(normalized.length)) digits.add(normalized)
    else if (normalized.startsWith('0') && [10, 11].includes(normalized.length)) digits.add(normalized)
  }
  return [...digits].map(formatKoreanPhoneNumber)
}

function singleLine(value: string): string {
  return value.trim().replace(/[\r\n]+/g, ' ')
}

function paragraph(value: string): string {
  return value
    .trim()
    .split(/\r?\n/)
    .map(line => line.trim())
    .filter(Boolean)
    .join('\n  ')
}

function confirmedLabels(
  answers: RegistrationAnswers,
  key: string,
  excludedValues: string[] = ['unknown'],
): string[] {
  const labels = ANSWER_LABELS[key] ?? {}
  return [...new Set(valuesFor(answers, key))]
    .filter(value => !excludedValues.includes(value))
    .map(value => labels[value])
    .filter((value): value is string => Boolean(value))
}

function optionalLine(label: string, value: string): string | null {
  const normalized = singleLine(value)
  return normalized ? `- ${label}: ${normalized}` : null
}

function optionalParagraphLine(label: string, value: string): string | null {
  const normalized = paragraph(value)
  return normalized ? `- ${label}: ${normalized}` : null
}

function optionalValuesLine(label: string, values: string[]): string | null {
  return values.length > 0 ? `- ${label}: ${values.join(' · ')}` : null
}

function outlineLines(value: string): string[] {
  return value
    .split(/\r?\n/)
    .map(line => line.trim().replace(/^[-•]\s*/, ''))
    .filter(Boolean)
    .map(line => `- ${line}`)
}

function isOutlineText(value: string): boolean {
  return value.split(/\r?\n/).some(line => /^\s*[-•]?\s*[^:\n]{1,40}:\s*\S/.test(line))
}

function userActionsFor(answers: RegistrationAnswers): string[] {
  const actions = [
    ...confirmedLabels(answers, 'exposed_info'),
    ...confirmedLabels(answers, 'digital_action'),
    ...confirmedLabels(answers, 'app_action'),
    ...confirmedLabels(answers, 'trade_status'),
  ]
  return [...new Set(actions)]
}

function impactsFor(answers: RegistrationAnswers): string[] {
  return [
    ...confirmedLabels(answers, 'exposed_info', ['none', 'unknown']),
    ...confirmedLabels(answers, 'trade_status', ['no_payment', 'unknown', 'seller_off_platform']),
  ]
}

export function createDamageReportDraft(
  answers: RegistrationAnswers,
  input: DamageReportInput,
): DamageReportDraft {
  const missingFields: string[] = []
  const requiredDirectFields: Array<[string, string]> = [
    ['피해 일시', input.occurredAt],
    ['피해 금액', input.amount],
    ['연락·거래 서비스 또는 장소', input.serviceOrPlace],
    ['상대방 이름·닉네임·아이디', input.counterpartyIdentity],
    ['구체적인 피해 내역', input.damageDetails],
    ['피해 발생·진행 경위', input.incidentNarrative],
  ]
  requiredDirectFields.forEach(([label, value]) => {
    if (!value.trim()) missingFields.push(label)
  })
  if (input.evidenceMaterials.length === 0) missingFields.push('보유 증거자료')

  const damageTypes = confirmedLabels(answers, 'financial_loss', ['none', 'unknown'])
  const requestedActions = confirmedLabels(answers, 'requested_action', ['unknown'])
  const userActions = userActionsFor(answers)
  const impacts = impactsFor(answers)
  const additionalDemand = confirmedLabels(answers, 'additional_demand', ['unknown'])
  const damageDetailsIsOutline = isOutlineText(input.damageDetails)
  const incidentNarrativeIsOutline = isOutlineText(input.incidentNarrative)
  const draftLines: string[] = []
  const addSection = (title: string, sectionLines: Array<string | null>) => {
    draftLines.push(title)
    draftLines.push(...sectionLines.filter((line): line is string => Boolean(line)))
    draftLines.push('')
  }

  addSection('1. 상대방(피신고인으로 추정되는 사람) 정보', [
    optionalLine('상대방 이름·닉네임·아이디', input.counterpartyIdentity),
    optionalLine('전화번호', input.phone),
    optionalLine('이메일', input.email),
    optionalLine('은행명', input.bank),
    optionalLine('계좌번호', input.account),
  ])
  addSection('2. 피해 일시', [
    optionalLine('피해가 발생한 날짜와 시각', input.occurredAt),
  ])
  addSection('3. 피해 장소', [
    optionalLine('연락 또는 거래가 이루어진 서비스·사이트·앱·장소', input.serviceOrPlace),
  ])
  addSection('4. 피해 내역', [
    ...(damageDetailsIsOutline
      ? outlineLines(input.damageDetails)
      : [
          optionalLine('유형', damageTypes.join(' · ')),
          optionalLine('피해 금액', input.amount),
          optionalParagraphLine('손실 내용', input.damageDetails),
          optionalValuesLine('전달·노출 정보', impacts),
        ]),
  ])
  addSection('5. 범죄 피해 과정', [
    ...(incidentNarrativeIsOutline
      ? outlineLines(input.incidentNarrative)
      : [
          optionalValuesLine('상대방 요구', requestedActions),
          optionalValuesLine('내가 한 행동·노출 정보', userActions),
          optionalValuesLine('추가 연락·추가 송금 요구', additionalDemand),
          optionalParagraphLine('피해 발생·진행 경위', input.incidentNarrative),
          optionalParagraphLine('현재 상황', input.currentSituation),
        ]),
    ...(incidentNarrativeIsOutline ? [optionalParagraphLine('현재 상황', input.currentSituation)] : []),
  ])
  if (input.evidenceMaterials.length > 0) {
    addSection('6. 보유하거나 제출할 증거자료', input.evidenceMaterials.map(item => `- ${singleLine(item)}`))
  }

  return {
    missingFields,
    text: [
      'ECRM 사이버사기 피해 진술 참고 초안',
      '',
      '이 문서는 ECRM 신고 내용을 작성하고 「증거자료 첨부 > 기타 첨부(게시물 등)」에 올리기 위한 참고 초안입니다.',
      '사실과 다른 내용이 없는지 확인하고 필요한 항목은 ECRM에서 직접 보완해주세요.',
      '이 파일을 생성·다운로드하거나 첨부한 것만으로 신고가 접수되지는 않으며, ECRM 입력 항목도 직접 작성해야 합니다.',
      '',
      ...draftLines,
    ].join('\n'),
  }
}
