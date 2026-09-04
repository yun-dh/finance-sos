'use client'

import { useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import {
  requestBankCandidates,
  requestInstitutionContact,
  requestOCR,
  type AnalysisResult,
  type BankCandidate,
  type InstitutionContact,
  type RouteDraft,
  type RouteId,
  type RouteRecommendation,
  type RoutingAnalysis,
  type TransferCandidate,
} from '../lib/api'
import { extractPhoneCandidates } from '../lib/registration-summary'
import { CURRENCY_OPTIONS, formatAmountInput, formatCurrencyAmount, type CurrencyCode, uniqueNonEmptyLines } from '../lib/formatting'
import RouteEvidenceDisclosure, { officialActionLabel } from './RouteEvidenceDisclosure'
import styles from './RouteRegistrationPanel.module.css'

interface RouteRegistrationPanelProps {
  analysis: AnalysisResult | null
  routing: RoutingAnalysis
  drafts: RouteDraft[]
  selectedRouteIds: Set<RouteId>
  activeRouteId: RouteId | null
  onSelectRoute: (routeId: RouteId) => void
  ecrmContent: ReactNode
  initialEvidenceFiles: File[]
}

const BANK_OPTIONS = [
  'KB국민은행', '신한은행', '우리은행', '하나은행', 'NH농협은행', 'IBK기업은행',
  'SC제일은행', '한국씨티은행', '케이뱅크', '카카오뱅크', '토스뱅크', '새마을금고',
  '신협', 'Sh수협은행', 'BNK부산은행', 'BNK경남은행', 'iM뱅크', '광주은행',
  '전북은행', '제주은행', '우체국', '저축은행',
]

const CONTACT_METHODS = [
  ['phone', '전화'],
  ['message', '문자'],
  ['messenger', '메신저·SNS'],
  ['app', '앱·원격제어'],
  ['web', '링크·QR·사이트'],
  ['email', '이메일'],
  ['other', '기타'],
] as const

const KISA_EXPOSURE_OPTIONS = [
  ['name', '이름·성명'],
  ['contact', '연락처'],
  ['address', '주소'],
  ['account', '계좌번호·예금정보'],
  ['card', '카드번호·결제정보'],
  ['identity', '신분증·고유식별정보'],
  ['credentials', '아이디·비밀번호'],
  ['authentication', '인증번호·OTP'],
  ['transaction', '거래·송금내역'],
  ['location', '위치·접속기록'],
  ['health', '건강·민감정보'],
  ['other', '기타'],
] as const

const KISA_INCIDENT_TYPES = [
  '해킹·무단접근',
  '악성코드·랜섬웨어',
  '피싱·스미싱·악성링크',
  '계정 탈취',
  '서비스 거부·장애',
  '정보 유출·노출',
  '변조·삭제',
  '기타',
] as const

const KISA_DEVICE_SERVICES = [
  '휴대전화',
  'PC·노트북',
  '태블릿',
  '서버·웹사이트',
  '이메일',
  '메신저·SNS',
  '금융·결제 앱',
  '클라우드·온라인 서비스',
  '기타',
] as const

const EXPOSURE_ALIASES: Record<string, string[]> = {
  name: ['name', '이름', '성명'],
  contact: ['contact_basic', '연락처', '전화번호', 'contact'],
  address: ['address', '주소'],
  account: ['account_number', '계좌', '예금'],
  card: ['card_details', '카드'],
  identity: ['identity_document', '신분증', '주민등록', '운전면허', '여권', '고유식별'],
  credentials: ['credentials', '아이디', '비밀번호', '로그인'],
  authentication: ['verification_code', '인증번호', 'otp', '보안카드'],
  transaction: ['transaction', '거래', '송금', '이체'],
  location: ['location', '위치', '접속기록'],
  health: ['health', '건강', '민감정보'],
  other: ['other', '기타'],
}

function draftFieldOrder(draft: RouteDraft | undefined): string[] {
  if (!draft) return []
  return [...new Set([
    ...Object.keys(draft.fields),
    ...draft.missing_fields.filter(field => !Object.prototype.hasOwnProperty.call(draft.fields, field)),
  ])]
}

function factText(value: { raw_value?: string; normalized_value?: string } | null | undefined): string {
  return value?.raw_value?.trim() || value?.normalized_value?.trim() || ''
}

function transferCandidatesFor(analysis: AnalysisResult | null): TransferCandidate[] {
  if (analysis?.transfer_candidates?.length) return analysis.transfer_candidates
  return (analysis?.case_facts?.transactions ?? [])
    .filter(transaction => transaction.transaction_type === 'transfer')
    .map((transaction, index) => ({
      id: `case-fact-transfer-${transaction.source_evidence_id}-${index}`,
      source_filename: analysis?.case_facts?.evidence.find(
        evidence => evidence.evidence_id === transaction.source_evidence_id,
      )?.filename ?? '정규화된 사건자료',
      bank: factText(transaction.receiving_financial_company) || null,
      account: factText(transaction.account) || null,
      amount: factText(transaction.amount) || null,
      occurred_at: factText(transaction.occurred_at) || null,
      counterparty: factText(transaction.counterparty) || null,
      counterparty_kind: 'person' as const,
      counterparty_verification: 'not_checked' as const,
      evidence_lines: [],
      confidence: transaction.confidence,
    }))
}

interface AccountOption {
  id: string
  account: string
  description: string
  candidate?: TransferCandidate
}

function accountOptionsFor(analysis: AnalysisResult | null): AccountOption[] {
  const candidates = transferCandidatesFor(analysis)
  const options: AccountOption[] = []
  const seen = new Set<string>()
  candidates.forEach(candidate => {
    const account = candidate.account?.trim()
    if (!account || seen.has(account)) return
    seen.add(account)
    options.push({
      id: candidate.id,
      account,
      description: [candidate.bank, candidate.source_filename].filter(Boolean).join(' · '),
      candidate,
    })
  })
  ;(analysis?.case_facts?.bank_accounts ?? []).forEach((fact, index) => {
    const account = factText(fact)
    if (!account || seen.has(account)) return
    seen.add(account)
    options.push({ id: `case-fact-account-${index}`, account, description: 'OCR에서 찾은 계좌번호' })
  })
  return options
}

interface RecipientOption {
  id: string
  name: string
  description: string
}

function recipientOptionsFor(analysis: AnalysisResult | null): RecipientOption[] {
  const options: RecipientOption[] = []
  const seen = new Set<string>()
  transferCandidatesFor(analysis).forEach(candidate => {
    const name = candidate.counterparty?.trim()
    if (!name || seen.has(name)) return
    seen.add(name)
    options.push({ id: `recipient-${candidate.id}`, name, description: candidate.source_filename })
  })
  ;(analysis?.case_facts?.counterparties ?? []).forEach((fact, index) => {
    const name = factText(fact)
    if (!name || seen.has(name)) return
    seen.add(name)
    options.push({ id: `recipient-fact-${index}`, name, description: 'OCR에서 찾은 이름 후보' })
  })
  return options
}

interface PhoneOption {
  id: string
  number: string
  label: string
  description: string
}

function phoneOptionsFor(analysis: AnalysisResult | null): PhoneOption[] {
  const options: PhoneOption[] = []
  const seen = new Set<string>()
  const add = (number: string, label: string, description: string) => {
    const normalized = number.trim()
    const key = normalized.replace(/\D/g, '') || normalized
    if (!normalized || seen.has(key)) return
    seen.add(key)
    options.push({ id: `phone-${options.length}`, number: normalized, label, description })
  }

  ;(analysis?.case_facts?.messages ?? []).forEach(message => {
    const number = factText(message.phone_number)
    if (number) add(number, factText(message.sender) || '저장되지 않은 번호 후보', '메시지 발신자 정보')
  })
  ;(analysis?.case_facts?.phone_numbers ?? []).forEach(fact => {
    const number = factText(fact)
    if (number) add(number, '저장되지 않은 번호 후보', 'OCR에서 찾은 전화번호')
  })
  extractPhoneCandidates(analysis?.display_ocr_text).forEach(number => {
    add(number, '저장되지 않은 번호 후보', 'OCR 원문에서 찾은 번호')
  })
  return options
}

interface NamedOption {
  id: string
  label: string
  description: string
}

function namedOptionsFor(analysis: AnalysisResult | null): NamedOption[] {
  const options: NamedOption[] = []
  const seen = new Set<string>()
  const add = (label: string, description: string) => {
    const normalized = label.trim()
    if (!normalized || seen.has(normalized)) return
    seen.add(normalized)
    options.push({ id: `named-${options.length}`, label: normalized, description })
  }
  ;(analysis?.case_facts?.suspected_organizations ?? []).forEach(fact => add(factText(fact), 'OCR에서 확인한 기관 후보'))
  ;(analysis?.case_facts?.counterparties ?? []).forEach(fact => add(factText(fact), 'OCR에서 확인한 상대방 후보'))
  ;(analysis?.case_facts?.messages ?? []).forEach(message => add(factText(message.sender), '메시지 발신자 후보'))
  return options
}

function dateTimeInputValue(value: string | undefined): string {
  const normalized = value?.trim() ?? ''
  if (!normalized) return ''
  const iso = normalized.match(/^(\d{4}-\d{2}-\d{2})(?:[T ](\d{2}:\d{2}))?/)
  if (iso) return `${iso[1]}T${iso[2] ?? '00:00'}`
  const korean = normalized.match(/^(\d{4})년\s*(\d{1,2})월\s*(\d{1,2})일(?:\s*(\d{1,2}):(\d{2}))?/)
  if (!korean) return ''
  const [, year, month, day, hour = '00', minute = '00'] = korean
  return `${year}-${month.padStart(2, '0')}-${day.padStart(2, '0')}T${hour.padStart(2, '0')}:${minute}`
}

function selectedIdsFromValue(value: string | undefined, options: readonly string[]): string[] {
  const normalized = value?.toLowerCase() ?? ''
  return options.filter(option => normalized.includes(option.toLowerCase()))
}

function freeTextOutsideOptions(value: string | undefined, options: readonly string[]): string {
  const optionSet = new Set(options)
  return (value ?? '')
    .split(/\s*·\s*/)
    .map(item => item.trim())
    .filter(item => item && !optionSet.has(item))
    .join(' · ')
}

function exposureIdsFromDraft(value: string | undefined): string[] {
  const normalized = value?.toLowerCase() ?? ''
  return Object.entries(EXPOSURE_ALIASES)
    .filter(([, aliases]) => aliases.some(alias => normalized.includes(alias.toLowerCase())))
    .map(([id]) => id)
}

function fileKey(file: File): string {
  return `${file.name}:${file.size}:${file.lastModified}`
}

function isImageFile(file: File): boolean {
  return file.type.startsWith('image/')
}

function isAudioFile(file: File): boolean {
  return file.type.startsWith('audio/') || /\.(m4a|mp3|wav|ogg|amr|aac)$/i.test(file.name)
}

function evidenceNames(files: File[]): string {
  return files.map(file => file.name).join(' · ')
}

function formatPhoneForDisplay(value: string): string {
  const digits = value.replace(/\D/g, '')
  if (digits.length === 8) return `${digits.slice(0, 4)}-${digits.slice(4)}`
  if (digits.startsWith('050') && digits.length === 12) return `${digits.slice(0, 4)}-${digits.slice(4, 8)}-${digits.slice(8)}`
  if (digits.startsWith('050') && digits.length === 11) return `${digits.slice(0, 4)}-${digits.slice(4, 7)}-${digits.slice(7)}`
  if (digits.startsWith('02')) {
    return digits.length === 9
      ? `${digits.slice(0, 2)}-${digits.slice(2, 5)}-${digits.slice(5)}`
      : `${digits.slice(0, 2)}-${digits.slice(2, 6)}-${digits.slice(6)}`
  }
  return digits.length === 10
    ? `${digits.slice(0, 3)}-${digits.slice(3, 6)}-${digits.slice(6)}`
    : `${digits.slice(0, 3)}-${digits.slice(3, 7)}-${digits.slice(7)}`
}

function sourceLabel(source: BankCandidate['source']): string {
  if (source === 'openai') return 'AI 형식 후보'
  if (source === 'ocr') return 'OCR 확인값'
  return '계좌번호 형식 후보'
}

function useOutlineDraft(lines: string[]) {
  const generated = useMemo(() => uniqueNonEmptyLines(lines).join('\n'), [lines])
  const [value, setValue] = useState(generated)
  const [edited, setEdited] = useState(false)

  useEffect(() => {
    if (!edited) setValue(generated)
  }, [edited, generated])

  return {
    value,
    update: (next: string) => {
      setEdited(true)
      setValue(next)
    },
    regenerate: () => {
      setEdited(false)
      setValue(generated)
    },
  }
}

function ConfirmedOutlineDraft({ value, onChange, onRegenerate }: {
  value: string
  onChange: (value: string) => void
  onRegenerate: () => void
}) {
  const lines = uniqueNonEmptyLines(value.split('\n'))
  return (
    <section className={styles.confirmedOutline} aria-label="확인된 정보 개괄식 초안">
      <div className={styles.confirmedOutlineHeader}>
        <div>
          <strong>확인된 정보로 개괄식 초안 작성</strong>
          <p>선택하거나 직접 입력한 내용만 요약합니다. 빈칸은 추측하지 않아요.</p>
        </div>
        <button type="button" className={styles.secondaryAction} onClick={onRegenerate}>확인된 정보로 다시 작성</button>
      </div>
      {lines.length > 0 && (
        <div className={styles.outlineChips} aria-label="개괄식 초안 요약">
          {lines.map(line => <span key={line} className={styles.outlineChip}>{line.replace(/^[-•]\s*/, '')}</span>)}
        </div>
      )}
      <details className={styles.outlineEditor}>
        <summary>문장 초안 직접 수정</summary>
        <textarea
          rows={Math.min(7, Math.max(3, lines.length || 3))}
          value={value}
          onChange={event => onChange(event.target.value)}
          placeholder="선택·입력한 정보가 이곳에 개괄식으로 표시됩니다."
          aria-label="확인된 정보 개괄식 초안 내용"
        />
      </details>
    </section>
  )
}

function RouteDraftEditor({ route, draft }: { route: RouteRecommendation; draft?: RouteDraft }) {
  const fields = useMemo(() => draftFieldOrder(draft), [draft])
  const [fieldValues, setFieldValues] = useState<Record<string, string>>(() => draft?.fields ?? {})
  const [copyState, setCopyState] = useState<'idle' | 'success' | 'error'>('idle')
  const outline = useOutlineDraft(useMemo(() => fields.filter(field => fieldValues[field]?.trim()).map(field => `${field}: ${fieldValues[field].trim()}`), [fields, fieldValues]))

  useEffect(() => {
    setFieldValues(draft?.fields ?? {})
    setCopyState('idle')
  }, [draft])

  const copyText = [route.label, '', outline.value].filter(Boolean).join('\n')

  const copyDraft = async () => {
    try {
      await navigator.clipboard.writeText(copyText)
      setCopyState('success')
    } catch {
      setCopyState('error')
    }
  }

  return (
    <section aria-labelledby="route-draft-title" className={styles.routeDraft}>
      <div className={styles.routeDraftHeader}>
        <div>
          <p className={styles.eyebrow}>선택한 경로 신고 자료</p>
          <h3 id="route-draft-title">{route.label}</h3>
        </div>
        <button type="button" onClick={() => void copyDraft()} className={styles.copyButton}>신고 자료 초안 복사</button>
      </div>
      <p className={styles.routeDraftIntro}>필요한 항목만 확인하고 빈칸을 채운 뒤 초안을 복사하세요.</p>
      <details className={styles.guidanceDetails}>
        <summary>작성 방법 보기</summary>
        <p className={styles.routeDraftSubnote}>OCR·CaseFacts에서 확인된 값은 자동으로 채웠습니다. 원본 자료와 대조하고 빈 항목만 추가로 작성해주세요.</p>
      </details>
      {fields.length > 0 ? (
        <div className={styles.routeFields}>
          {fields.map(field => (
            <label key={field} className={styles.routeField}>
              <span>{field}</span>
              <textarea
                value={fieldValues[field] ?? ''}
                onChange={event => {
                  setFieldValues(current => ({ ...current, [field]: event.target.value }))
                  setCopyState('idle')
                }}
                rows={field.includes('내용') || field.includes('경위') || field.includes('상태') ? 3 : 2}
                placeholder={`${field} (확인 필요)`}
              />
            </label>
          ))}
        </div>
      ) : (
        <p className={styles.warningText}>이 경로에 필요한 정보를 아직 확인하지 못했습니다. 공식 상담 화면에서 직접 확인해주세요.</p>
      )}
      {fields.filter(field => !fieldValues[field]?.trim()).length > 0 && (
        <p className={styles.missingFields}>추가 확인 필요: {fields.filter(field => !fieldValues[field]?.trim()).join(' · ')}</p>
      )}
      <ConfirmedOutlineDraft value={outline.value} onChange={outline.update} onRegenerate={outline.regenerate} />
      <div className={styles.routeMeta}>
        {route.contact && <span>{route.contact}</span>}
        {route.official_url && <a href={route.official_url} target="_blank" rel="noreferrer" className={styles.officialAction}>{officialActionLabel(route.route_id)} ↗</a>}
        <RouteEvidenceDisclosure route={route} />
      </div>
      <p role="status" aria-live="polite" className={styles.copyStatus}>
        {copyState === 'success' && '초안을 복사했습니다. 공식 기관 화면에서 사실관계를 확인한 뒤 제출하세요.'}
        {copyState === 'error' && '복사하지 못했습니다. 내용을 직접 선택해 복사해주세요.'}
      </p>
      <details className={styles.disclaimerDetails}>
        <summary>주의사항</summary>
        <p className={styles.copyDisclaimer}>이 화면은 자동 제출하지 않습니다. AI 추천은 법률 판단이 아니며, 사용자가 최종 확인해야 합니다.</p>
      </details>
    </section>
  )
}

interface TransferTreeValue {
  transferStatus: 'yes' | 'no' | null
  selectedAccountId: string | null
  account: string
  bank: string
  occurredAt: string
  amount: string
  currency: CurrencyCode
  recipient: string
}

const EMPTY_TRANSFER_VALUE: TransferTreeValue = {
  transferStatus: null,
  selectedAccountId: null,
  account: '',
  bank: '',
  occurredAt: '',
  amount: '',
  currency: 'KRW',
  recipient: '',
}

interface TransferTreeProps {
  analysis: AnalysisResult | null
  value: TransferTreeValue
  onChange: (value: TransferTreeValue) => void
  showInstitutionContact: boolean
  showRecipient: boolean
}

function TransferTree({ analysis, value, onChange, showInstitutionContact, showRecipient }: TransferTreeProps) {
  const accountOptions = useMemo(() => accountOptionsFor(analysis), [analysis])
  const recipientOptions = useMemo(() => recipientOptionsFor(analysis), [analysis])
  const selectedCandidate = accountOptions.find(option => option.id === value.selectedAccountId)?.candidate
  const [inferredBanks, setInferredBanks] = useState<BankCandidate[]>([])
  const [inferenceState, setInferenceState] = useState<'idle' | 'loading' | 'done'>('idle')
  const [manualBankMode, setManualBankMode] = useState(false)
  const [institutionContact, setInstitutionContact] = useState<InstitutionContact | null>(selectedCandidate?.institution_contact ?? null)
  const [contactOpen, setContactOpen] = useState(false)
  const [contactState, setContactState] = useState<'idle' | 'loading'>('idle')

  useEffect(() => {
    setInferredBanks([])
    setInferenceState('idle')
    setManualBankMode(false)
    setInstitutionContact(selectedCandidate?.institution_contact ?? null)
    setContactOpen(false)
  }, [selectedCandidate?.id, value.account])

  const parsedBankCandidates = selectedCandidate?.bank_candidates?.length
    ? selectedCandidate.bank_candidates
    : selectedCandidate?.bank
      ? [{ bank: selectedCandidate.bank, confidence: 0.99, reason: 'OCR에서 금융회사명이 함께 확인된 값입니다. 원본과 대조해주세요.', source: 'ocr' as const }]
      : []
  const bankCandidates = [...parsedBankCandidates, ...inferredBanks].filter((candidate, index, candidates) => (
    candidates.findIndex(item => item.bank === candidate.bank) === index
  ))
  const bankOptions = [...new Set([...bankCandidates.map(candidate => candidate.bank), ...BANK_OPTIONS])]

  const selectAccount = (option: AccountOption) => {
    onChange({
      ...value,
      transferStatus: 'yes',
      selectedAccountId: option.id,
      account: option.account,
      bank: option.candidate?.bank ?? '',
      occurredAt: '',
      amount: '',
    })
  }

  const editAccount = (account: string) => {
    onChange({ ...value, selectedAccountId: null, account, bank: '', occurredAt: '', amount: '' })
  }

  const selectBank = (bank: string) => {
    if (bank === '__manual__') {
      setManualBankMode(true)
      setInstitutionContact(null)
      onChange({ ...value, bank: '' })
      return
    }
    setManualBankMode(false)
    const candidateContact = selectedCandidate?.bank === bank ? selectedCandidate.institution_contact ?? null : null
    setInstitutionContact(candidateContact)
    setContactOpen(false)
    onChange({ ...value, bank })
  }

  const runBankInference = async () => {
    if (!value.account.trim()) return
    setInferenceState('loading')
    const candidates = await requestBankCandidates(value.account.trim())
    setInferredBanks(candidates)
    setInferenceState('done')
  }

  const revealContact = async () => {
    let resolved = institutionContact
    if (!resolved || resolved.phone_numbers.length === 0) {
      if (!value.bank.trim()) return
      setContactState('loading')
      resolved = await requestInstitutionContact(value.bank.trim())
      setInstitutionContact(resolved)
      setContactState('idle')
    }
    const firstPhone = resolved?.phone_numbers[0]
    const isMobileLike = typeof window !== 'undefined' && Boolean(window.matchMedia?.('(pointer: coarse)').matches)
    if (firstPhone && isMobileLike) {
      window.location.href = firstPhone.href
      return
    }
    setContactOpen(true)
  }

  return (
    <section className={styles.flowSection} aria-labelledby="transfer-tree-title">
      <div className={styles.flowHeader}>
        <div>
          <h4 id="transfer-tree-title"><span className={styles.stepNumber}>1</span>송금 여부를 먼저 확인해주세요</h4>
          <p className={styles.flowDescription}>O를 선택하면 계좌번호 → 은행 → 송금 시각·금액 순서로 입력할 수 있어요.</p>
        </div>
      </div>
      <div className={styles.choiceGrid} role="group" aria-label="송금 여부">
        <button type="button" className={styles.choiceButton} aria-pressed={value.transferStatus === 'yes'} onClick={() => onChange({ ...value, transferStatus: 'yes' })}>O · 송금했어요</button>
        <button type="button" className={styles.choiceButton} aria-pressed={value.transferStatus === 'no'} onClick={() => onChange({ ...value, transferStatus: 'no', selectedAccountId: null, account: '', bank: '', occurredAt: '', amount: '' })}>X · 송금하지 않았어요</button>
      </div>

      {value.transferStatus === 'yes' && (
        <>
          <fieldset className={styles.fieldGroup}>
            <legend><span className={styles.stepNumber}>2</span>사기 이용 의심 계좌번호</legend>
            <p className={styles.fieldHint}>파싱된 계좌번호가 있으면 원본과 대조한 뒤 하나를 선택하세요. 없으면 직접 입력할 수 있어요.</p>
            {accountOptions.length > 0 && (
              <div className={styles.choiceGrid}>
                {accountOptions.map(option => (
                  <button key={option.id} type="button" className={styles.choiceButton} aria-pressed={value.selectedAccountId === option.id} onClick={() => selectAccount(option)}>
                    {option.account}
                    {option.description && <small>{option.description}</small>}
                  </button>
                ))}
              </div>
            )}
            <input
              type="text"
              inputMode="numeric"
              autoComplete="off"
              value={value.account}
              onChange={event => editAccount(event.target.value)}
              placeholder="계좌번호를 직접 입력하세요"
              aria-label="사기 이용 의심 계좌번호 직접 입력"
            />
          </fieldset>

          {value.account.trim() && (
            <fieldset className={styles.fieldGroup}>
              <legend><span className={styles.stepNumber}>3</span>은행을 선택해주세요</legend>
              <p className={styles.fieldHint}>계좌번호 형식은 참고용입니다. 은행을 확정하지 않고 후보를 몇 개만 보여드리므로 원본에서 직접 확인하세요.</p>
              <select
                value={manualBankMode ? '__manual__' : value.bank}
                onChange={event => selectBank(event.target.value)}
                aria-label="은행 선택"
              >
                <option value="">은행을 선택하세요</option>
                {bankOptions.map(bank => <option key={bank} value={bank}>{bank}</option>)}
                <option value="__manual__">은행을 찾지 못했어요 · 직접 입력</option>
              </select>
              {bankCandidates.length > 0 && (
                <div className={styles.choiceGrid} aria-label="계좌번호 형식 은행 후보">
                  {bankCandidates.map(candidate => (
                    <button key={candidate.bank} type="button" className={styles.choiceButton} aria-pressed={value.bank === candidate.bank} onClick={() => selectBank(candidate.bank)}>
                      <span className={styles.bankChoiceLabel}>{candidate.bank}</span>
                      <small>{sourceLabel(candidate.source)} · {Math.round(candidate.confidence * 100)}%</small>
                    </button>
                  ))}
                </div>
              )}
              <button type="button" className={styles.secondaryAction} onClick={() => void runBankInference()} disabled={inferenceState === 'loading'}>
                {inferenceState === 'loading' ? '은행 후보 확인 중…' : '계좌번호 형식으로 후보 다시 확인'}
              </button>
              {inferenceState === 'done' && bankCandidates.length === 0 && <p className={styles.fieldHint}>형식만으로 확인 가능한 후보가 없어요. 아래에서 은행을 직접 선택하거나 모르는 상태로 둘 수 있어요.</p>}
              {manualBankMode && (
                <input type="text" value={value.bank} onChange={event => onChange({ ...value, bank: event.target.value })} placeholder="은행명을 직접 입력하세요 (모르면 비워두기)" aria-label="은행명 직접 입력" />
              )}
              {value.bank.trim() && (
                <div className={styles.selectedBank} aria-label={`선택한 은행: ${value.bank}`}>
                  <span>선택한 은행 <strong>{value.bank}</strong></span>
                </div>
              )}
            </fieldset>
          )}

          {value.bank.trim() && showInstitutionContact && (
            <div className={styles.contactBanner} aria-live="polite">
              <div className={styles.contactBannerHeader}>
                <div>
                  <p className={styles.contactKicker}>송금 일시보다 먼저 확인할 긴급 연락</p>
                  <h5>{value.bank} 피해 신고·지급정지</h5>
                  <p className={styles.contactDescription}>송금에 사용한 금융회사에 피해 사실을 알리고 지급정지 가능 여부를 바로 확인하세요.</p>
                </div>
                <button type="button" className={styles.contactAction} onClick={() => void revealContact()} disabled={contactState === 'loading'}>
                  {contactState === 'loading' ? '연락처 찾는 중…' : '연락처 확인·전화하기'}
                </button>
              </div>
              {contactOpen && institutionContact && (
                <div className={styles.contactDetails}>
                  <p>{institutionContact.notice}</p>
                  {institutionContact.phone_numbers.length > 0 ? (
                    <ul>
                      {institutionContact.phone_numbers.map(phone => (
                        <li key={phone.number}>
                          <a href={phone.href}>{formatPhoneForDisplay(phone.number)}</a>
                          {phone.source_url && <small>출처 <a href={phone.source_url} target="_blank" rel="noreferrer">공식·검색 원문 ↗</a></small>}
                        </li>
                      ))}
                    </ul>
                  ) : <p>확인된 전화번호가 없어요. 기관 공식 홈페이지에서 직접 확인해주세요.</p>}
                </div>
              )}
            </div>
          )}

          {value.account.trim() && (
            <>
              <div className={styles.twoColumnFields}>
                <label className={styles.specialField}>
                  <span><span className={styles.stepNumber}>4</span>송금 시각</span>
                  <input type="datetime-local" value={value.occurredAt} onChange={event => onChange({ ...value, occurredAt: event.target.value })} />
                </label>
                <label className={styles.specialField}>
                  <span>송금 금액</span>
                  <div className={styles.amountInputGroup}>
                    <select value={value.currency} onChange={event => onChange({ ...value, currency: event.target.value as CurrencyCode })} aria-label="송금 금액 통화">
                      {CURRENCY_OPTIONS.map(option => <option key={option.code} value={option.code}>{option.label}</option>)}
                    </select>
                    <input type="text" inputMode="numeric" value={value.amount} onChange={event => onChange({ ...value, amount: formatAmountInput(event.target.value) })} placeholder="금액을 직접 입력하세요" aria-label="송금 금액" />
                  </div>
                  <small className={styles.amountPreview}>{formatCurrencyAmount(value.amount, value.currency) || '금액을 입력하면 쉼표로 표시됩니다.'}</small>
                </label>
              </div>
              {showRecipient && recipientOptions.length > 0 && (
                <fieldset className={styles.fieldGroup}>
                  <legend>수취인 이름을 선택해주세요</legend>
                  <p className={styles.fieldHint}>OCR에서 여러 이름이 확인되면 원본과 대조한 뒤 하나를 선택하세요.</p>
                  <div className={styles.choiceGrid}>
                    {recipientOptions.map(option => (
                      <button key={option.id} type="button" className={styles.choiceButton} aria-pressed={value.recipient === option.name} onClick={() => onChange({ ...value, recipient: value.recipient === option.name ? '' : option.name })}>
                        {option.name}<small>{option.description}</small>
                      </button>
                    ))}
                  </div>
                </fieldset>
              )}
            </>
          )}
        </>
      )}
      {value.transferStatus === 'no' && <p className={styles.fieldHint}>송금하지 않았다면 계좌번호·은행·금액 입력란은 표시하지 않습니다. 1394 신고에는 의심 연락의 사실만 정리하면 돼요.</p>}
    </section>
  )
}

function FinancePaymentStopDraftEditor({ route, analysis }: { route: RouteRecommendation; analysis: AnalysisResult | null }) {
  const [transfer, setTransfer] = useState<TransferTreeValue>(EMPTY_TRANSFER_VALUE)
  const [narrative, setNarrative] = useState('')
  const [copyState, setCopyState] = useState<'idle' | 'success' | 'error'>('idle')
  const outline = useOutlineDraft(useMemo(() => uniqueNonEmptyLines([
    `송금 여부: ${transfer.transferStatus === 'yes' ? 'O' : transfer.transferStatus === 'no' ? 'X' : '확인 필요'}`,
    transfer.account ? `사기 이용 의심 계좌번호: ${transfer.account}` : '',
    transfer.bank ? `송금 금융회사: ${transfer.bank}` : '',
    transfer.occurredAt ? `송금 시각: ${transfer.occurredAt}` : '',
    transfer.amount ? `송금 금액: ${formatCurrencyAmount(transfer.amount, transfer.currency)}` : '',
    transfer.recipient ? `수취인: ${transfer.recipient}` : '',
    narrative.trim() ? `피해 경위: ${narrative.trim()}` : '',
  ]), [narrative, transfer]))
  const copyDraft = async () => {
    const lines = [route.label, '', outline.value].filter(Boolean).join('\n')
    try {
      await navigator.clipboard.writeText(lines)
      setCopyState('success')
    } catch {
      setCopyState('error')
    }
  }

  return (
    <section className={`${styles.specialDraft} ${styles['specialDraft--urgent']}`} aria-labelledby="financial-stop-title">
      <div className={styles.routeDraftHeader}>
        <div>
          <p className={styles.sectionEyebrow}>선택한 경로 신고 자료</p>
          <h3 id="financial-stop-title">{route.label}</h3>
        </div>
        <button type="button" onClick={() => void copyDraft()} className={styles.primaryAction}>신고 자료 초안 복사</button>
      </div>
      <p className={styles.specialDraftIntro}>송금한 금융회사에 먼저 연락해 피해 사실을 알리고 지급정지 가능 여부를 확인하세요.</p>
      <div className={styles.urgentCallout}><strong>지금 바로 확인</strong>송금 시각을 입력하기 전에 금융회사를 선택하면 화면 위쪽에서 고객센터 연락처를 확인할 수 있어요.</div>
      <TransferTree analysis={analysis} value={transfer} onChange={setTransfer} showInstitutionContact showRecipient />
      <label className={styles.narrativeField}>
        <span>피해 경위 <em>선택</em></span>
        <textarea rows={4} value={narrative} onChange={event => { setNarrative(event.target.value); setCopyState('idle') }} placeholder="언제, 누구에게, 어떤 이유로 송금했는지 직접 확인한 사실을 적어주세요." />
      </label>
      <ConfirmedOutlineDraft value={outline.value} onChange={outline.update} onRegenerate={outline.regenerate} />
      <div className={styles.routeActions}>
        {route.official_url && <a href={route.official_url} target="_blank" rel="noreferrer" className={styles.officialAction}>{officialActionLabel(route.route_id)} ↗</a>}
        <RouteEvidenceDisclosure route={route} />
      </div>
      <p role="status" aria-live="polite" className={styles.copyStatus}>
        {copyState === 'success' && '초안을 복사했습니다. 금융회사 공식 상담원에게 사실관계를 다시 확인받으세요.'}
        {copyState === 'error' && '복사하지 못했습니다. 내용을 직접 선택해 복사해주세요.'}
      </p>
    </section>
  )
}

function VoicePhishing1394DraftEditor({ route, analysis }: { route: RouteRecommendation; analysis: AnalysisResult | null }) {
  const phoneOptions = useMemo(() => phoneOptionsFor(analysis), [analysis])
  const [methods, setMethods] = useState<string[]>([])
  const [selectedPhone, setSelectedPhone] = useState('')
  const [transfer, setTransfer] = useState<TransferTreeValue>(EMPTY_TRANSFER_VALUE)
  const [narrative, setNarrative] = useState('')
  const [copyState, setCopyState] = useState<'idle' | 'success' | 'error'>('idle')
  const outline = useOutlineDraft(useMemo(() => uniqueNonEmptyLines([
    methods.length > 0 ? `접촉 방식: ${methods.join(' · ')}` : '',
    selectedPhone ? `의심 전화번호: ${selectedPhone}` : '',
    `송금 여부: ${transfer.transferStatus === 'yes' ? 'O' : transfer.transferStatus === 'no' ? 'X' : '확인 필요'}`,
    transfer.account ? `상대 계좌번호: ${transfer.account}` : '',
    transfer.bank ? `은행: ${transfer.bank}` : '',
    transfer.occurredAt ? `송금 시각: ${transfer.occurredAt}` : '',
    transfer.amount ? `송금 금액: ${formatCurrencyAmount(transfer.amount, transfer.currency)}` : '',
    transfer.recipient ? `수취인: ${transfer.recipient}` : '',
    narrative.trim() ? `피해 경위: ${narrative.trim()}` : '',
  ]), [methods, narrative, selectedPhone, transfer]))

  const toggleMethod = (method: string) => {
    setMethods(current => current.includes(method) ? current.filter(item => item !== method) : [...current, method])
  }

  const copyDraft = async () => {
    const lines = [route.label, '', outline.value].filter(Boolean).join('\n')
    try {
      await navigator.clipboard.writeText(lines)
      setCopyState('success')
    } catch {
      setCopyState('error')
    }
  }

  return (
    <section className={styles.specialDraft} aria-labelledby="voice-1394-title">
      <div className={styles.routeDraftHeader}>
        <div>
          <p className={styles.sectionEyebrow}>선택한 경로 신고 자료</p>
          <h3 id="voice-1394-title">{route.label}</h3>
        </div>
        <button type="button" onClick={() => void copyDraft()} className={styles.primaryAction}>신고 자료 초안 복사</button>
      </div>
      <p className={styles.specialDraftIntro}>파싱 결과를 그대로 확정하지 않습니다. 연락 방식·의심 번호·송금 여부를 사용자가 직접 선택하면 필요한 다음 항목이 열립니다.</p>

      <section className={styles.flowSection} aria-labelledby="contact-method-title">
        <div className={styles.flowHeader}><div><h4 id="contact-method-title"><span className={styles.stepNumber}>1</span>어떤 방식으로 접촉했나요?</h4><p className={styles.flowDescription}>여러 방식을 함께 선택할 수 있어요.</p></div></div>
        <div className={styles.choiceGrid} role="group" aria-label="접촉 방식">
          {CONTACT_METHODS.map(([id, label]) => <button key={id} type="button" className={styles.choiceButton} aria-pressed={methods.includes(id)} onClick={() => toggleMethod(id)}>{label}</button>)}
        </div>
      </section>

      <section className={styles.flowSection} aria-labelledby="suspected-phone-title">
        <div className={styles.flowHeader}><div><h4 id="suspected-phone-title"><span className={styles.stepNumber}>2</span>의심 전화번호를 선택해주세요</h4><p className={styles.flowDescription}>저장되지 않았거나 ‘보이스 피싱’처럼 저장된 번호 후보입니다. 원본과 대조한 뒤 선택하세요.</p></div></div>
        {phoneOptions.length > 0 ? (
          <div className={styles.choiceGrid} role="group" aria-label="의심 전화번호 후보">
            {phoneOptions.map(option => <button key={option.id} type="button" className={styles.choiceButton} aria-pressed={selectedPhone === option.number} onClick={() => setSelectedPhone(current => current === option.number ? '' : option.number)}>{option.label}: {formatPhoneForDisplay(option.number)}<small>{option.description}</small></button>)}
          </div>
        ) : <p className={styles.fieldHint}>OCR에서 전화번호를 찾지 못했어요. 아래에 직접 입력할 수 있습니다.</p>}
        <label className={styles.specialField}>
          <span>전화번호 직접 입력 <em>선택</em></span>
          <input type="tel" inputMode="tel" value={selectedPhone} onChange={event => setSelectedPhone(event.target.value)} placeholder="확인한 의심 전화번호" />
        </label>
      </section>

      <TransferTree analysis={analysis} value={transfer} onChange={setTransfer} showInstitutionContact={false} showRecipient />
      <label className={styles.narrativeField}>
        <span>신고 내용·피해 경위 <em>선택</em></span>
        <textarea rows={4} value={narrative} onChange={event => { setNarrative(event.target.value); setCopyState('idle') }} placeholder="상대방이 누구라고 했고 무엇을 요구했는지 직접 확인한 사실을 적어주세요." />
      </label>
      <ConfirmedOutlineDraft value={outline.value} onChange={outline.update} onRegenerate={outline.regenerate} />
      <div className={styles.specialActions}><button type="button" className={styles.primaryAction} onClick={() => void copyDraft()}>1394 신고 자료 초안 복사</button></div>
      <p role="status" aria-live="polite" className={styles.copyStatus}>
        {copyState === 'success' && '초안을 복사했습니다. 1394 상담원에게 원본 자료와 함께 사실관계를 확인받으세요.'}
        {copyState === 'error' && '복사하지 못했습니다. 내용을 직접 선택해 복사해주세요.'}
      </p>
    </section>
  )
}

interface EvidencePickerProps {
  label: string
  hint: string
  files: File[]
  initialFiles: File[]
  onChange: (files: File[]) => void
  onFilesAdded?: (files: File[]) => void
}

function EvidencePicker({ label, hint, files, initialFiles, onChange, onFilesAdded }: EvidencePickerProps) {
  const [previews, setPreviews] = useState<Array<{ file: File; url: string }>>([])
  const [error, setError] = useState('')
  const initialFileKeys = useMemo(() => new Set(initialFiles.map(fileKey)), [initialFiles])

  useEffect(() => {
    const nextPreviews = files.map(file => ({ file, url: URL.createObjectURL(file) }))
    setPreviews(nextPreviews)
    return () => nextPreviews.forEach(preview => URL.revokeObjectURL(preview.url))
  }, [files])

  const mergeFiles = (incoming: File[]) => {
    const accepted = incoming.filter(file => isImageFile(file) || isAudioFile(file))
    const next = [...files, ...accepted].filter((file, index, all) => (
      all.findIndex(candidate => fileKey(candidate) === fileKey(file)) === index
    )).slice(0, 8)
    if (accepted.length !== incoming.length) setError('사진 또는 통화 녹음 파일만 추가할 수 있어요.')
    else if (files.length + accepted.length > 8) setError('한 경로에 자료는 최대 8개까지 추가할 수 있어요.')
    else setError('')
    onChange(next)
    if (accepted.length > 0) onFilesAdded?.(accepted)
  }

  const reusableImages = initialFiles.filter(isImageFile)
  const hasReusableImage = reusableImages.some(file => !files.some(current => fileKey(current) === fileKey(file)))

  return (
    <section className={styles.evidencePicker} aria-label={`${label} 첨부 영역`}>
      <div className={styles.evidencePickerHeader}>
        <div>
          <h5>{label}</h5>
          <p className={styles.evidenceHint}>{hint}</p>
        </div>
        <div className={styles.evidencePickerActions}>
          <label className={styles.uploadButton}>
            <span>사진·파일 추가</span>
            <input
              type="file"
              accept="image/*,audio/*"
              multiple
              onChange={event => {
                mergeFiles(Array.from(event.currentTarget.files ?? []))
                event.currentTarget.value = ''
              }}
            />
          </label>
          {hasReusableImage && (
            <button type="button" className={styles.secondaryAction} onClick={() => mergeFiles(reusableImages)}>
              기존 OCR 사진 다시 사용 ({reusableImages.length})
            </button>
          )}
        </div>
      </div>
      {files.length > 0 ? (
        <div className={styles.evidenceGrid}>
          {previews.map(preview => (
            <article key={fileKey(preview.file)} className={styles.evidenceCard}>
              {isImageFile(preview.file) ? (
                <img className={styles.evidenceImage} src={preview.url} alt={`${label}: ${preview.file.name}`} />
              ) : (
                <div className={styles.audioPreview}>
                  <span aria-hidden="true" className={styles.audioIcon}>♫</span>
                  <audio controls preload="metadata" src={preview.url} aria-label={`${preview.file.name} 통화 녹음`} />
                </div>
              )}
              <div className={styles.evidenceCaption}>
                <span className={styles.evidenceTypeBadge}>{isAudioFile(preview.file) ? '통화 녹음' : initialFileKeys.has(fileKey(preview.file)) ? '기존 OCR 사진' : '직접 추가'}</span>
                <span title={preview.file.name}>{preview.file.name}</span>
                <button type="button" onClick={() => onChange(files.filter(file => fileKey(file) !== fileKey(preview.file)))}>삭제</button>
              </div>
            </article>
          ))}
        </div>
      ) : (
        <p className={styles.emptyEvidence}>아직 첨부된 자료가 없어요. 위 버튼으로 사진 또는 통화 녹음을 추가하세요.</p>
      )}
      {error && <p role="alert" className={styles.uploadError}>{error}</p>}
    </section>
  )
}

function RouteReferenceActions({ route }: { route: RouteRecommendation }) {
  return (
    <div className={styles.routeActions}>
      {route.contact && <span className={styles.fieldHint}>{route.contact}</span>}
      {route.official_url && <a href={route.official_url} target="_blank" rel="noreferrer" className={styles.officialAction}>{officialActionLabel(route.route_id)} ↗</a>}
      <RouteEvidenceDisclosure route={route} />
    </div>
  )
}

interface RouteEvidenceFiles {
  primary: File[]
  content: File[]
}

function KisaPrivacyDraftEditor({ route, draft, analysis, evidence, initialFiles, onEvidenceChange }: {
  route: RouteRecommendation
  draft?: RouteDraft
  analysis: AnalysisResult | null
  evidence: File[]
  initialFiles: File[]
  onEvidenceChange: (files: File[]) => void
}) {
  const [occurredAt, setOccurredAt] = useState(dateTimeInputValue(draft?.fields['발생 일시']))
  const [party, setParty] = useState(draft?.fields['유출 주체·상대방'] ?? '')
  const [exposureIds, setExposureIds] = useState(exposureIdsFromDraft(draft?.fields['노출 정보']))
  const [incident, setIncident] = useState(draft?.fields['침해·유출 내용'] ?? '')
  const [currentSituation, setCurrentSituation] = useState(draft?.fields['현재 조치'] ?? '')
  const [copyState, setCopyState] = useState<'idle' | 'success' | 'error'>('idle')
  const partyOptions = useMemo(() => namedOptionsFor(analysis), [analysis])
  const parsedExposureIds = useMemo(() => exposureIdsFromDraft(draft?.fields['노출 정보']), [draft])
  const outline = useOutlineDraft(useMemo(() => uniqueNonEmptyLines([
    `발생 일시: ${occurredAt || '확인 필요'}`,
    `유출 주체·상대방: ${party || '확인 필요'}`,
    `노출 정보: ${exposureIds.map(id => KISA_EXPOSURE_OPTIONS.find(([optionId]) => optionId === id)?.[1]).filter(Boolean).join(' · ') || '확인 필요'}`,
    incident.trim() ? `침해·유출 내용: ${incident.trim()}` : '',
    currentSituation.trim() ? `현재 조치: ${currentSituation.trim()}` : '',
    evidence.length > 0 ? `증거자료: ${evidenceNames(evidence)}` : '',
  ]), [currentSituation, occurredAt, party, exposureIds, incident, evidence]))

  const copyDraft = async () => {
    const lines = [route.label, '', outline.value].filter(Boolean).join('\n')
    try { await navigator.clipboard.writeText(lines); setCopyState('success') } catch { setCopyState('error') }
  }

  const toggleExposure = (id: string) => {
    setExposureIds(current => current.includes(id) ? current.filter(item => item !== id) : [...current, id])
    setCopyState('idle')
  }

  return (
    <section className={styles.specialDraft} aria-labelledby="kisa-privacy-title">
      <div className={styles.routeDraftHeader}>
        <div><p className={styles.sectionEyebrow}>선택한 경로 신고 자료</p><h3 id="kisa-privacy-title">{route.label}</h3></div>
        <button type="button" onClick={() => void copyDraft()} className={styles.primaryAction}>신고 자료 초안 복사</button>
      </div>
      <p className={styles.specialDraftIntro}>KISA 신고 항목에 맞춰 파싱 후보를 검토하고, 모르는 내용은 직접 입력할 수 있어요. 선택한 사진은 파일명만 남기지 않고 화면에서 미리 확인합니다.</p>
      <div className={styles.specialFields}>
        <label className={styles.specialField}><span>발생 일시</span><input type="datetime-local" value={occurredAt} onChange={event => { setOccurredAt(event.target.value); setCopyState('idle') }} /><small className={styles.fieldHint}>원본 자료를 확인한 뒤 날짜와 시각을 직접 선택하세요.</small></label>
        <fieldset className={styles.fieldGroup}>
          <legend>유출 주체·상대방</legend>
          <p className={styles.fieldHint}>파싱된 기관·상대방 후보를 선택하거나 아래에 직접 입력하세요.</p>
          {partyOptions.length > 0 && <div className={styles.choiceGrid}>{partyOptions.map(option => <button key={option.id} type="button" className={styles.choiceButton} aria-pressed={party === option.label} onClick={() => setParty(current => current === option.label ? '' : option.label)}>{option.label}<small>{option.description}</small></button>)}</div>}
          <input value={party} onChange={event => setParty(event.target.value)} placeholder="유출 주체 또는 상대방을 직접 입력하세요" aria-label="유출 주체·상대방 직접 입력" />
        </fieldset>
        <fieldset className={styles.fieldGroup}>
          <legend>노출 정보</legend>
          <p className={styles.fieldHint}>KISA 개인정보 침해 신고에서 확인하는 대표 정보 항목입니다. 해당하는 하위 항목을 모두 선택하세요.</p>
          <div className={styles.choiceGrid}>{KISA_EXPOSURE_OPTIONS.map(([id, label]) => <button key={id} type="button" className={styles.choiceButton} aria-pressed={exposureIds.includes(id)} onClick={() => toggleExposure(id)}>{label}{parsedExposureIds.includes(id) && <small>분석에서 찾은 후보</small>}</button>)}</div>
        </fieldset>
        <label className={styles.specialField}><span>침해·유출 내용</span><textarea rows={4} value={incident} onChange={event => { setIncident(event.target.value); setCopyState('idle') }} placeholder="어떤 개인정보가 어떤 경로로 침해·유출되었는지 직접 확인한 사실을 적어주세요." /></label>
        <label className={styles.specialField}><span>현재 조치 <em>선택</em></span><textarea rows={3} value={currentSituation} onChange={event => { setCurrentSituation(event.target.value); setCopyState('idle') }} placeholder="비밀번호 변경, 계정 잠금, 기관 통보 등 현재 조치" /></label>
      </div>
      <p className={styles.evidenceGuidance}>KISA에 제출할 때는 침해 사실을 확인할 수 있는 화면 캡처, 이체·거래 내역, 유출·침해 내역 등 원본 자료를 준비하세요.</p>
      <EvidencePicker label="증거자료" hint="사진을 직접 추가하거나 앞 단계 OCR에 사용한 사진을 다시 가져오세요." files={evidence} initialFiles={initialFiles} onChange={onEvidenceChange} />
      <ConfirmedOutlineDraft value={outline.value} onChange={outline.update} onRegenerate={outline.regenerate} />
      <RouteReferenceActions route={route} />
      <p role="status" aria-live="polite" className={styles.copyStatus}>{copyState === 'success' && '초안을 복사했습니다. KISA 공식 화면에서 원본과 대조한 뒤 제출하세요.'}{copyState === 'error' && '복사하지 못했습니다. 내용을 직접 선택해 복사해주세요.'}</p>
    </section>
  )
}

function KisaSecurityDraftEditor({ route, draft, evidence, initialFiles, onEvidenceChange }: {
  route: RouteRecommendation
  draft?: RouteDraft
  evidence: File[]
  initialFiles: File[]
  onEvidenceChange: (files: File[]) => void
}) {
  const [occurredAt, setOccurredAt] = useState(dateTimeInputValue(draft?.fields['발생 일시']))
  const [incidentTypeIds, setIncidentTypeIds] = useState<string[]>(selectedIdsFromValue(draft?.fields['침해 유형'], KISA_INCIDENT_TYPES))
  const [deviceIds, setDeviceIds] = useState<string[]>(selectedIdsFromValue(draft?.fields['관련 기기·서비스'], KISA_DEVICE_SERVICES))
  const [deviceText, setDeviceText] = useState(freeTextOutsideOptions(draft?.fields['관련 기기·서비스'], KISA_DEVICE_SERVICES))
  const [maliciousTarget, setMaliciousTarget] = useState(draft?.fields['악성 URL·앱'] ?? '')
  const [currentSituation, setCurrentSituation] = useState(draft?.fields['현재 상태'] ?? '')
  const [copyState, setCopyState] = useState<'idle' | 'success' | 'error'>('idle')
  const toggle = (id: string, setter: (update: (current: string[]) => string[]) => void) => setter(current => current.includes(id) ? current.filter(item => item !== id) : [...current, id])
  const selectedLabels = (ids: string[], options: readonly string[]) => options.filter(option => ids.includes(option))
  const outline = useOutlineDraft(useMemo(() => uniqueNonEmptyLines([
    `발생 일시: ${occurredAt || '확인 필요'}`,
    `침해 유형: ${incidentTypeIds.join(' · ') || '확인 필요'}`,
    `관련 기기·서비스: ${[...new Set([...selectedLabels(deviceIds, KISA_DEVICE_SERVICES), deviceText.trim()].filter(Boolean))].join(' · ') || '확인 필요'}`,
    maliciousTarget.trim() ? `악성 URL·앱: ${maliciousTarget.trim()}` : '',
    currentSituation.trim() ? `현재 상태: ${currentSituation.trim()}` : '',
    evidence.length > 0 ? `증거자료: ${evidenceNames(evidence)}` : '',
  ]), [occurredAt, incidentTypeIds, deviceIds, deviceText, maliciousTarget, currentSituation, evidence]))

  const copyDraft = async () => {
    const lines = [route.label, '', outline.value].filter(Boolean).join('\n')
    try { await navigator.clipboard.writeText(lines); setCopyState('success') } catch { setCopyState('error') }
  }

  return (
    <section className={styles.specialDraft} aria-labelledby="kisa-security-title">
      <div className={styles.routeDraftHeader}><div><p className={styles.sectionEyebrow}>선택한 경로 신고 자료</p><h3 id="kisa-security-title">{route.label}</h3></div><button type="button" onClick={() => void copyDraft()} className={styles.primaryAction}>신고 자료 초안 복사</button></div>
      <p className={styles.specialDraftIntro}>침해사고 신고에서 확인할 유형과 기기·서비스를 하위 항목으로 나눴습니다. 분석값은 후보일 뿐이므로 원본과 대조해 선택하세요.</p>
      <div className={styles.specialFields}>
        <label className={styles.specialField}><span>발생 일시</span><input type="datetime-local" value={occurredAt} onChange={event => { setOccurredAt(event.target.value); setCopyState('idle') }} /><small className={styles.fieldHint}>원본 기록을 확인해 사용자가 직접 선택하세요.</small></label>
        <fieldset className={styles.fieldGroup}><legend>침해 유형</legend><p className={styles.fieldHint}>해킹·악성코드·서비스 장애 등 해당하는 유형을 모두 선택하세요.</p><div className={styles.choiceGrid}>{KISA_INCIDENT_TYPES.map(option => <button key={option} type="button" className={styles.choiceButton} aria-pressed={incidentTypeIds.includes(option)} onClick={() => { toggle(option, setIncidentTypeIds); setCopyState('idle') }}>{option}</button>)}</div></fieldset>
        <fieldset className={styles.fieldGroup}><legend>관련 기기·서비스</legend><p className={styles.fieldHint}>침해가 발생한 기기나 온라인 서비스를 모두 선택하고, 아래에 세부 내용을 보완하세요.</p><div className={styles.choiceGrid}>{KISA_DEVICE_SERVICES.map(option => <button key={option} type="button" className={styles.choiceButton} aria-pressed={deviceIds.includes(option)} onClick={() => { toggle(option, setDeviceIds); setCopyState('idle') }}>{option}</button>)}</div><input value={deviceText} onChange={event => setDeviceText(event.target.value)} placeholder="관련 기기·서비스를 직접 입력하세요" aria-label="관련 기기·서비스 직접 입력" /></fieldset>
        <label className={styles.specialField}><span>악성 URL·앱 <em>선택</em></span><input value={maliciousTarget} onChange={event => setMaliciousTarget(event.target.value)} placeholder="확인한 URL, 앱 이름 또는 패키지명" /></label>
        <label className={styles.specialField}><span>현재 상태 <em>선택</em></span><textarea rows={3} value={currentSituation} onChange={event => setCurrentSituation(event.target.value)} placeholder="기기 격리, 비밀번호 변경, 앱 삭제 여부 등" /></label>
      </div>
      <p className={styles.evidenceGuidance}>KISA 침해사고 신고에는 침해 화면 캡처, 로그·경보, 악성 URL·앱 화면, 조치 내역 등 사실을 확인할 수 있는 자료를 준비하세요.</p>
      <EvidencePicker label="증거자료" hint="사진을 직접 추가하거나 앞 단계 OCR에 사용한 사진을 다시 가져오세요." files={evidence} initialFiles={initialFiles} onChange={onEvidenceChange} />
      <ConfirmedOutlineDraft value={outline.value} onChange={outline.update} onRegenerate={outline.regenerate} />
      <RouteReferenceActions route={route} />
      <p role="status" aria-live="polite" className={styles.copyStatus}>{copyState === 'success' && '초안을 복사했습니다. KISA 공식 화면에서 원본과 대조한 뒤 제출하세요.'}{copyState === 'error' && '복사하지 못했습니다. 내용을 직접 선택해 복사해주세요.'}</p>
    </section>
  )
}

function KisaCallerIdDraftEditor({ route, draft, analysis, evidence, content, initialFiles, onEvidenceChange, onContentChange }: {
  route: RouteRecommendation
  draft?: RouteDraft
  analysis: AnalysisResult | null
  evidence: File[]
  content: File[]
  initialFiles: File[]
  onEvidenceChange: (files: File[]) => void
  onContentChange: (files: File[]) => void
}) {
  const phoneOptions = useMemo(() => phoneOptionsFor(analysis), [analysis])
  const [phone, setPhone] = useState(draft?.fields['발신번호'] ?? '')
  const [receivedAt, setReceivedAt] = useState(dateTimeInputValue(draft?.fields['수신 일시']))
  const [callText, setCallText] = useState(draft?.fields['통화·문자 내용'] ?? '')
  const [reason, setReason] = useState(draft?.fields['변작 의심 이유'] ?? '')
  const [copyState, setCopyState] = useState<'idle' | 'success' | 'error'>('idle')
  const outline = useOutlineDraft(useMemo(() => uniqueNonEmptyLines([
    `발신번호: ${phone || '확인 필요'}`,
    `수신 일시: ${receivedAt || '확인 필요'}`,
    callText.trim() ? `통화·문자 내용: ${callText.trim()}` : '',
    reason.trim() ? `변작 의심 이유: ${reason.trim()}` : '',
    evidence.length > 0 ? `증거자료: ${evidenceNames(evidence)}` : '',
    content.length > 0 ? `통화·문자 원본: ${evidenceNames(content)}` : '',
  ]), [phone, receivedAt, callText, reason, evidence, content]))
  const copyDraft = async () => {
    const lines = [route.label, '', outline.value].filter(Boolean).join('\n')
    try { await navigator.clipboard.writeText(lines); setCopyState('success') } catch { setCopyState('error') }
  }
  return (
    <section className={styles.specialDraft} aria-labelledby="kisa-caller-title">
      <div className={styles.routeDraftHeader}><div><p className={styles.sectionEyebrow}>선택한 경로 신고 자료</p><h3 id="kisa-caller-title">{route.label}</h3></div><button type="button" onClick={() => void copyDraft()} className={styles.primaryAction}>신고 자료 초안 복사</button></div>
      <p className={styles.specialDraftIntro}>발신번호 후보를 선택하고 수신 시각을 직접 입력하세요. 통화 녹음이나 문자 캡처는 별도 원본 자료로 첨부할 수 있습니다.</p>
      <div className={styles.specialFields}>
        <fieldset className={styles.fieldGroup}><legend>발신번호</legend><p className={styles.fieldHint}>앞 단계에서 파싱한 번호가 여러 개면 원본과 대조해 하나를 선택하세요.</p>{phoneOptions.length > 0 && <div className={styles.choiceGrid}>{phoneOptions.map(option => <button key={option.id} type="button" className={styles.choiceButton} aria-pressed={phone === option.number} onClick={() => setPhone(current => current === option.number ? '' : option.number)}>{option.label}: {formatPhoneForDisplay(option.number)}<small>{option.description}</small></button>)}</div>}<input type="tel" inputMode="tel" value={phone} onChange={event => setPhone(event.target.value)} placeholder="발신번호를 직접 입력하세요" aria-label="발신번호 직접 입력" /></fieldset>
        <label className={styles.specialField}><span>수신 일시</span><input type="datetime-local" value={receivedAt} onChange={event => setReceivedAt(event.target.value)} /><small className={styles.fieldHint}>통화기록·문자 화면을 확인한 뒤 사용자가 직접 선택하세요.</small></label>
        <label className={styles.specialField}><span>통화·문자 내용 <em>선택</em></span><textarea rows={4} value={callText} onChange={event => setCallText(event.target.value)} placeholder="통화 녹음이나 문자 캡처를 확인해 핵심 내용을 직접 보완하세요." /></label>
        <label className={styles.specialField}><span>변작 의심 이유 <em>선택</em></span><textarea rows={3} value={reason} onChange={event => setReason(event.target.value)} placeholder="표시된 번호와 실제 발신자가 다르다고 의심한 이유" /></label>
      </div>
      <p className={styles.evidenceGuidance}>발신번호·수신 시각이 보이는 통화기록 또는 문자 캡처를 준비하세요. 통화 내용은 녹음 파일, 문자 내용은 원본 캡처를 함께 첨부하면 검토하기 쉽습니다.</p>
      <EvidencePicker label="증거자료" hint="통화기록·문자 화면 사진을 직접 추가하거나 OCR 사진을 다시 가져오세요." files={evidence} initialFiles={initialFiles} onChange={onEvidenceChange} />
      <EvidencePicker label="통화·문자 원본" hint="갤럭시 통화 녹음(.m4a 등) 또는 문자 내용 캡처를 추가하세요." files={content} initialFiles={initialFiles} onChange={onContentChange} />
      <ConfirmedOutlineDraft value={outline.value} onChange={outline.update} onRegenerate={outline.regenerate} />
      <RouteReferenceActions route={route} />
      <p role="status" aria-live="polite" className={styles.copyStatus}>{copyState === 'success' && '초안을 복사했습니다. KISA 공식 화면에서 원본과 대조한 뒤 제출하세요.'}{copyState === 'error' && '복사하지 못했습니다. 내용을 직접 선택해 복사해주세요.'}</p>
    </section>
  )
}

function KisaSpamDraftEditor({ route, draft, analysis, evidence, initialFiles, onEvidenceChange }: {
  route: RouteRecommendation
  draft?: RouteDraft
  analysis: AnalysisResult | null
  evidence: File[]
  initialFiles: File[]
  onEvidenceChange: (files: File[]) => void
}) {
  const phoneOptions = useMemo(() => phoneOptionsFor(analysis), [analysis])
  const senderOptions = useMemo(() => namedOptionsFor(analysis), [analysis])
  const [sender, setSender] = useState(draft?.fields['발신자'] ?? '')
  const [phone, setPhone] = useState(draft?.fields['발신번호'] ?? '')
  const [receivedAt, setReceivedAt] = useState(dateTimeInputValue(draft?.fields['수신 일시']))
  const [spamContent, setSpamContent] = useState(draft?.fields['스팸 내용'] ?? '')
  const [url, setUrl] = useState(draft?.fields['URL'] ?? '')
  const [ocrState, setOcrState] = useState<'idle' | 'loading' | 'done' | 'error'>('idle')
  const ocrFileKeysRef = useRef(new Set<string>())
  const [copyState, setCopyState] = useState<'idle' | 'success' | 'error'>('idle')
  const outline = useOutlineDraft(useMemo(() => uniqueNonEmptyLines([
    `발신자: ${sender || '확인 필요'}`,
    `발신번호: ${phone || '확인 필요'}`,
    `수신 일시: ${receivedAt || '확인 필요'}`,
    spamContent.trim() ? `스팸 내용: ${spamContent.trim()}` : '',
    url.trim() ? `URL: ${url.trim()}` : '',
    evidence.length > 0 ? `증거자료: ${evidenceNames(evidence)}` : '',
  ]), [sender, phone, receivedAt, spamContent, url, evidence]))

  const handleEvidenceChange = (files: File[]) => {
    onEvidenceChange(files)
  }

  const handleEvidenceAdded = (addedFiles: File[]) => {
    const images = addedFiles.filter(file => isImageFile(file) && !ocrFileKeysRef.current.has(fileKey(file)))
    if (images.length === 0) return
    images.forEach(file => ocrFileKeysRef.current.add(fileKey(file)))
    setOcrState('loading')
    void requestOCR(images).then(text => {
      if (!text?.trim()) {
        if (text === null) images.forEach(file => ocrFileKeysRef.current.delete(fileKey(file)))
        setOcrState(text === null ? 'error' : 'done')
        return
      }
      setSpamContent(current => current.trim() ? `${current.trim()}\n\n[문자 캡처 OCR]\n${text.trim()}` : text.trim())
      setOcrState('done')
    })
  }

  const copyDraft = async () => {
    const lines = [route.label, '', outline.value].filter(Boolean).join('\n')
    try { await navigator.clipboard.writeText(lines); setCopyState('success') } catch { setCopyState('error') }
  }

  return (
    <section className={styles.specialDraft} aria-labelledby="kisa-spam-title">
      <div className={styles.routeDraftHeader}><div><p className={styles.sectionEyebrow}>선택한 경로 신고 자료</p><h3 id="kisa-spam-title">{route.label}</h3></div><button type="button" onClick={() => void copyDraft()} className={styles.primaryAction}>신고 자료 초안 복사</button></div>
      <p className={styles.specialDraftIntro}>발신자와 발신번호를 나눠 확인하고, 수신 시각은 사용자가 직접 선택하세요. 문자 캡처를 올리면 내부 OCR로 스팸 내용을 보완합니다.</p>
      <div className={styles.specialFields}>
        <fieldset className={styles.fieldGroup}><legend>발신자</legend><p className={styles.fieldHint}>저장된 이름 또는 파싱된 발신자 후보를 선택하거나 직접 입력하세요.</p>{senderOptions.length > 0 && <div className={styles.choiceGrid}>{senderOptions.map(option => <button key={option.id} type="button" className={styles.choiceButton} aria-pressed={sender === option.label} onClick={() => setSender(current => current === option.label ? '' : option.label)}>{option.label}<small>{option.description}</small></button>)}</div>}<input value={sender} onChange={event => setSender(event.target.value)} placeholder="발신자 이름을 직접 입력하세요" aria-label="발신자 직접 입력" /></fieldset>
        <fieldset className={styles.fieldGroup}><legend>발신번호</legend><p className={styles.fieldHint}>여러 번호가 보이면 불법스팸 문자의 실제 발신번호를 선택하세요.</p>{phoneOptions.length > 0 && <div className={styles.choiceGrid}>{phoneOptions.map(option => <button key={option.id} type="button" className={styles.choiceButton} aria-pressed={phone === option.number} onClick={() => setPhone(current => current === option.number ? '' : option.number)}>{option.label}: {formatPhoneForDisplay(option.number)}<small>{option.description}</small></button>)}</div>}<input type="tel" inputMode="tel" value={phone} onChange={event => setPhone(event.target.value)} placeholder="발신번호를 직접 입력하세요" aria-label="스팸 발신번호 직접 입력" /></fieldset>
        <label className={styles.specialField}><span>수신 일시</span><input type="datetime-local" value={receivedAt} onChange={event => setReceivedAt(event.target.value)} /><small className={styles.fieldHint}>문자·통화 기록을 확인해 사용자가 직접 선택하세요.</small></label>
        <label className={styles.specialField}><span>스팸 내용</span><textarea rows={5} value={spamContent} onChange={event => setSpamContent(event.target.value)} placeholder="스팸 문자 또는 통화의 내용을 입력하세요." /><small className={styles.fieldHint}>{ocrState === 'loading' ? '문자 캡처에서 내용을 읽는 중…' : ocrState === 'done' ? '문자 캡처 OCR 내용을 입력란에 보완했습니다. 원본과 대조하세요.' : ocrState === 'error' ? 'OCR를 불러오지 못했어요. 내용을 직접 입력해주세요.' : '문자 캡처 사진을 추가하면 OCR 내용을 불러옵니다.'}</small></label>
        <label className={styles.specialField}><span>URL <em>선택</em></span><input value={url} onChange={event => setUrl(event.target.value)} placeholder="문자에 포함된 URL" /></label>
      </div>
      <p className={styles.evidenceGuidance}>KISA 불법스팸 신고는 발신번호·수신 시각·신고 내용을 확인할 수 있는 캡처가 중요합니다. 문자 캡처는 원본 화면 전체가 보이도록 준비하세요.</p>
      <EvidencePicker label="증거자료" hint="문자·통화기록 사진을 직접 추가하거나 앞 단계 OCR 사진을 다시 가져오세요." files={evidence} initialFiles={initialFiles} onChange={handleEvidenceChange} onFilesAdded={handleEvidenceAdded} />
      <ConfirmedOutlineDraft value={outline.value} onChange={outline.update} onRegenerate={outline.regenerate} />
      <RouteReferenceActions route={route} />
      <p role="status" aria-live="polite" className={styles.copyStatus}>{copyState === 'success' && '초안을 복사했습니다. KISA 공식 화면에서 원본과 대조한 뒤 제출하세요.'}{copyState === 'error' && '복사하지 못했습니다. 내용을 직접 선택해 복사해주세요.'}</p>
    </section>
  )
}

export default function RouteRegistrationPanel({
  analysis,
  routing,
  drafts,
  selectedRouteIds,
  activeRouteId,
  onSelectRoute,
  ecrmContent,
  initialEvidenceFiles,
}: RouteRegistrationPanelProps) {
  const draftByRoute = new Map(drafts.map(draft => [draft.route_id, draft]))
  const activeRoute = routing.routes.find(route => route.route_id === activeRouteId)
  const selectedCount = routing.routes.filter(route => selectedRouteIds.has(route.route_id)).length
  const [evidenceByRoute, setEvidenceByRoute] = useState<Record<string, RouteEvidenceFiles>>({})
  const evidenceFor = (routeId: RouteId): RouteEvidenceFiles => evidenceByRoute[routeId] ?? { primary: [], content: [] }
  const updateEvidence = (routeId: RouteId, slot: keyof RouteEvidenceFiles, files: File[]) => {
    setEvidenceByRoute(current => ({
      ...current,
      [routeId]: { ...(current[routeId] ?? { primary: [], content: [] }), [slot]: files },
    }))
  }

  return (
    <section aria-labelledby="registration-routes-title" style={{ marginBottom: 38 }}>
      <div className={styles.routeSummary}>
        <p className={styles.eyebrow}>분석 결과와 연결된 신고 자료</p>
        <h2 id="registration-routes-title">신고·상담 경로별로 준비하세요</h2>
        <p className={styles.routeSummaryText}>기관을 선택하면 필요한 입력 단계만 아래에 열립니다. 현재 {selectedCount}개 경로를 선택했어요.</p>
        <div role="tablist" aria-label="신고·상담 경로 선택" className={styles.routeTabs}>
          {routing.routes.map(route => {
            const selected = selectedRouteIds.has(route.route_id)
            const active = activeRoute?.route_id === route.route_id
            return (
              <button
                key={route.route_id}
                type="button"
                role="tab"
                aria-selected={active}
                aria-pressed={selected}
                onClick={() => onSelectRoute(route.route_id)}
                className={`${styles.routeTab} ${active ? styles.routeTabCurrent : selected ? styles.routeTabRetained : ''}`}
              >
                {route.label}
                <span className={route.applicable ? styles.recommendationBadge : styles.directBadge}>{route.applicable ? '추천' : '직접 선택'}</span>
                {active && <span className={styles.routeTabState}>현재</span>}
                {!active && selected && <span className={styles.routeTabState}>선택 유지</span>}
              </button>
            )
          })}
        </div>
        <details className={styles.guidanceDetails}>
          <summary>경로 선택 방법 보기</summary>
          <p className={styles.routeSummaryNote}>현재 경로를 다시 누르면 선택을 해제할 수 있습니다. 현재 선택은 진한 파랑, 선택 유지 항목은 연한 파랑, 추천 항목은 초록색 글씨로 표시됩니다.</p>
        </details>
      </div>

      {activeRoute?.route_id === 'ECRM' ? ecrmContent : activeRoute?.route_id === 'FINANCIAL_PAYMENT_STOP' ? (
        <FinancePaymentStopDraftEditor route={activeRoute} analysis={analysis} />
      ) : activeRoute?.route_id === 'VOICE_PHISHING_1394' ? (
        <VoicePhishing1394DraftEditor route={activeRoute} analysis={analysis} />
      ) : activeRoute?.route_id === 'KISA_PRIVACY' ? (
        <KisaPrivacyDraftEditor route={activeRoute} draft={draftByRoute.get(activeRoute.route_id)} analysis={analysis} evidence={evidenceFor(activeRoute.route_id).primary} initialFiles={initialEvidenceFiles} onEvidenceChange={files => updateEvidence(activeRoute.route_id, 'primary', files)} />
      ) : activeRoute?.route_id === 'KISA_SECURITY' ? (
        <KisaSecurityDraftEditor route={activeRoute} draft={draftByRoute.get(activeRoute.route_id)} evidence={evidenceFor(activeRoute.route_id).primary} initialFiles={initialEvidenceFiles} onEvidenceChange={files => updateEvidence(activeRoute.route_id, 'primary', files)} />
      ) : activeRoute?.route_id === 'KISA_CALLER_ID_SPOOFING' ? (
        <KisaCallerIdDraftEditor route={activeRoute} draft={draftByRoute.get(activeRoute.route_id)} analysis={analysis} evidence={evidenceFor(activeRoute.route_id).primary} content={evidenceFor(activeRoute.route_id).content} initialFiles={initialEvidenceFiles} onEvidenceChange={files => updateEvidence(activeRoute.route_id, 'primary', files)} onContentChange={files => updateEvidence(activeRoute.route_id, 'content', files)} />
      ) : activeRoute?.route_id === 'KISA_SPAM' ? (
        <KisaSpamDraftEditor route={activeRoute} draft={draftByRoute.get(activeRoute.route_id)} analysis={analysis} evidence={evidenceFor(activeRoute.route_id).primary} initialFiles={initialEvidenceFiles} onEvidenceChange={files => updateEvidence(activeRoute.route_id, 'primary', files)} />
      ) : activeRoute ? (
        <RouteDraftEditor route={activeRoute} draft={draftByRoute.get(activeRoute.route_id)} />
      ) : (
        <div className={styles.warningText}>위에서 준비할 신고·상담 경로를 선택해주세요.</div>
      )}
    </section>
  )
}
