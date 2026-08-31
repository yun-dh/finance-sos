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
  account: string
  bank: string
  amount: string
  occurredAt: string
  serviceOrPlace: string
  counterpartyIdentity: string
  incidentNarrative: string
  currentSituation: string
  evidenceMaterials: string[]
}

export interface DamageReportDraft {
  text: string
  missingFields: string[]
  missingFieldTargets: Array<{
    label: string
    targetId: string
  }>
  completion: {
    completed: number
    total: number
  }
  reviewSections: DamageReportReviewSection[]
}

export interface DamageReportReviewSection {
  id: 'overview' | 'counterparty' | 'timeline' | 'current' | 'evidence'
  title: string
  items: Array<{
    label: string
    value: string
    targetId?: string
  }>
}

export const EVIDENCE_OPTIONS = [
  '신분증',
  '이체확인증·결제내역서·입출금 거래내역',
  '문자·메신저 대화내역',
  '통화내역',
  '거래 게시물·상대방 프로필 캡처',
  '배송·거래 진행 내역',
  '설치 앱·기기 이상 화면 기록',
  '기타 직접 확인한 증거자료',
] as const

const REQUIRED_PLACEHOLDER = '[직접 작성 필요]'

type RequiredReportFieldKey =
  | 'occurredAt'
  | 'amount'
  | 'serviceOrPlace'
  | 'counterpartyIdentity'
  | 'incidentNarrative'
  | 'currentSituation'
  | 'evidenceMaterials'

const REQUIRED_REPORT_FIELDS: ReadonlyArray<{
  key: RequiredReportFieldKey
  label: string
  targetId: string
}> = [
  { key: 'occurredAt', label: '피해 일시', targetId: 'report-occurred-at' },
  { key: 'amount', label: '피해 금액', targetId: 'report-amount' },
  { key: 'serviceOrPlace', label: '연락·거래 서비스 또는 장소', targetId: 'report-service-or-place' },
  { key: 'counterpartyIdentity', label: '상대방 이름·닉네임·아이디', targetId: 'report-counterparty-identity' },
  { key: 'incidentNarrative', label: '피해 발생·진행 경위', targetId: 'report-incident-narrative' },
  { key: 'currentSituation', label: '피해 후 현재 상황', targetId: 'report-current-situation' },
  { key: 'evidenceMaterials', label: '보유 증거자료', targetId: 'report-evidence-materials' },
]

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
  const mapped = valuesFor(answers, key)
    .map(value => labels[value])
    .filter((value): value is string => Boolean(value))

  return mapped.length > 0 ? mapped : ['확인되지 않음']
}

function hasAnyAnswer(answers: RegistrationAnswers, key: string, expected: string[]): boolean {
  return valuesFor(answers, key).some(value => expected.includes(value))
}

export function createRegistrationSummary(answers: RegistrationAnswers): RegistrationSummary {
  const evidenceChecklist = [
    '신분증',
    '상대방과 주고받은 문자·메신저 대화 및 게시물 캡처',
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
    evidenceChecklist,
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

function directValue(value: string): string {
  return singleLine(value) || REQUIRED_PLACEHOLDER
}

function paragraphValue(value: string): string {
  return paragraph(value) || REQUIRED_PLACEHOLDER
}

function confirmedLabels(
  answers: RegistrationAnswers,
  key: string,
  excludedValues: string[] = ['unknown'],
): string[] {
  const labels = ANSWER_LABELS[key] ?? {}
  return valuesFor(answers, key)
    .filter(value => !excludedValues.includes(value))
    .map(value => labels[value])
    .filter((value): value is string => Boolean(value))
}

function joinOrRequired(values: string[]): string {
  return values.length > 0 ? values.join(' · ') : REQUIRED_PLACEHOLDER
}

function userActionsFor(answers: RegistrationAnswers): string[] {
  const actions = [
    ...confirmedLabels(answers, 'financial_loss'),
    ...confirmedLabels(answers, 'exposed_info'),
    ...confirmedLabels(answers, 'digital_action'),
    ...confirmedLabels(answers, 'app_action'),
    ...confirmedLabels(answers, 'trade_status'),
  ]
  return [...new Set(actions)]
}

function impactsFor(answers: RegistrationAnswers): string[] {
  return [
    ...confirmedLabels(answers, 'financial_loss', ['none', 'unknown']),
    ...confirmedLabels(answers, 'exposed_info', ['none', 'unknown']),
    ...confirmedLabels(answers, 'trade_status', ['no_payment', 'unknown', 'seller_off_platform']),
  ]
}

function hasRequiredReportValue(input: DamageReportInput, key: RequiredReportFieldKey): boolean {
  const value = input[key]
  return Array.isArray(value) ? value.length > 0 : value.trim().length > 0
}

export function createDamageReportDraft(
  answers: RegistrationAnswers,
  input: DamageReportInput,
): DamageReportDraft {
  const missingFieldTargets = REQUIRED_REPORT_FIELDS
    .filter(field => !hasRequiredReportValue(input, field.key))
    .map(({ label, targetId }) => ({ label, targetId }))
  const missingFields = missingFieldTargets.map(field => field.label)

  const damageTypes = confirmedLabels(answers, 'financial_loss', ['none', 'unknown'])
  const requestedActions = confirmedLabels(answers, 'requested_action', ['unknown'])
  const userActions = userActionsFor(answers)
  const impacts = impactsFor(answers)
  const additionalDemand = confirmedLabels(answers, 'additional_demand', ['unknown'])
  const reviewSections: DamageReportReviewSection[] = [
    {
      id: 'overview',
      title: '피해 개요',
      items: [
        { label: '피해 일시', value: directValue(input.occurredAt), targetId: 'report-occurred-at' },
        { label: '피해 금액', value: directValue(input.amount), targetId: 'report-amount' },
        { label: '피해 유형', value: joinOrRequired(damageTypes) },
        {
          label: '연락·거래 서비스 또는 장소',
          value: directValue(input.serviceOrPlace),
          targetId: 'report-service-or-place',
        },
      ],
    },
    {
      id: 'counterparty',
      title: '상대방·거래 정보',
      items: [
        {
          label: '이름·닉네임·아이디',
          value: directValue(input.counterpartyIdentity),
          targetId: 'report-counterparty-identity',
        },
        { label: '전화번호', value: directValue(input.phone), targetId: 'report-phone' },
        { label: '은행명', value: directValue(input.bank), targetId: 'report-bank' },
        { label: '계좌번호', value: directValue(input.account), targetId: 'report-account' },
      ],
    },
    {
      id: 'timeline',
      title: '시간순 피해 경위',
      items: [
        {
          label: '접근 및 진행 경위',
          value: paragraphValue(input.incidentNarrative),
          targetId: 'report-incident-narrative',
        },
        { label: '상대방이 요구한 내용', value: joinOrRequired(requestedActions) },
        { label: '사용자가 한 행동', value: joinOrRequired(userActions) },
        { label: '발생한 피해', value: joinOrRequired(impacts) },
      ],
    },
    {
      id: 'current',
      title: '피해 후 현재 상황',
      items: [
        { label: '추가 연락·요구 여부', value: joinOrRequired(additionalDemand) },
        {
          label: '현재 확인한 상황',
          value: paragraphValue(input.currentSituation),
          targetId: 'report-current-situation',
        },
      ],
    },
    {
      id: 'evidence',
      title: '보유 증거자료',
      items: [
        {
          label: '보유하거나 제출할 자료',
          value: input.evidenceMaterials.length > 0
            ? input.evidenceMaterials.map(singleLine).join('\n')
            : REQUIRED_PLACEHOLDER,
          targetId: 'report-evidence-materials',
        },
      ],
    },
  ]

  return {
    missingFields,
    missingFieldTargets,
    completion: {
      completed: REQUIRED_REPORT_FIELDS.length - missingFieldTargets.length,
      total: REQUIRED_REPORT_FIELDS.length,
    },
    reviewSections,
    text: [
      '사이버사기 피해 신고 내용 초안',
      '',
      '이 문서는 신고 사이트에 제출하기 전 내용을 정리하기 위한 초안입니다.',
      '사실과 다른 내용이 없는지 확인하고 [직접 작성 필요] 부분을 직접 보완해주세요.',
      '이 파일을 생성하거나 다운로드한 것만으로 신고가 접수되지는 않습니다.',
      '',
      '1. 피해 개요',
      `- 피해 일시: ${directValue(input.occurredAt)}`,
      `- 피해 금액: ${directValue(input.amount)}`,
      `- 피해 유형: ${joinOrRequired(damageTypes)}`,
      `- 연락 또는 거래가 이루어진 서비스·장소: ${directValue(input.serviceOrPlace)}`,
      '',
      '2. 상대방 정보',
      `- 상대방 이름·닉네임·아이디: ${directValue(input.counterpartyIdentity)}`,
      `- 전화번호: ${directValue(input.phone)}`,
      `- 은행명: ${directValue(input.bank)}`,
      `- 계좌번호: ${directValue(input.account)}`,
      '',
      '3. 피해 발생 경위',
      `- 언제: ${directValue(input.occurredAt)}`,
      `- 어디서 또는 어떤 서비스를 통해: ${directValue(input.serviceOrPlace)}`,
      `- 상대방이 어떤 말이나 행동으로 접근했는지: ${paragraphValue(input.incidentNarrative)}`,
      `- 상대방이 요구한 내용: ${joinOrRequired(requestedActions)}`,
      `- 사용자가 한 행동: ${joinOrRequired(userActions)}`,
      `- 발생한 피해: ${joinOrRequired(impacts)}`,
      '',
      '4. 피해 후 상황',
      `- 추가 연락·추가 송금 요구 여부: ${joinOrRequired(additionalDemand)}`,
      `- 연락 두절·미배송·계정 이상 등 현재 상태: ${paragraphValue(input.currentSituation)}`,
      '',
      '5. 보유하거나 제출할 증거자료',
      ...(input.evidenceMaterials.length > 0
        ? input.evidenceMaterials.map(item => `- ${singleLine(item)}`)
        : [`- ${REQUIRED_PLACEHOLDER}`]),
      '',
      '6. 요청 내용',
      '- 위 사실관계의 확인과 수사 및 필요한 피해구제 절차에 대한 안내를 요청합니다.',
    ].join('\n'),
  }
}
