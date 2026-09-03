'use client'

import { useEffect, useMemo, useState, type ReactNode } from 'react'
import {
  requestBankCandidates,
  requestInstitutionContact,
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
import styles from './RouteRegistrationPanel.module.css'

interface RouteRegistrationPanelProps {
  analysis: AnalysisResult | null
  routing: RoutingAnalysis
  drafts: RouteDraft[]
  selectedRouteIds: Set<RouteId>
  activeRouteId: RouteId | null
  onSelectRoute: (routeId: RouteId) => void
  ecrmContent: ReactNode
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

function draftFieldOrder(draft: RouteDraft | undefined): string[] {
  if (!draft) return []
  return [
    ...Object.keys(draft.fields),
    ...draft.missing_fields.filter(field => !Object.prototype.hasOwnProperty.call(draft.fields, field)),
  ]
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
    if (!normalized || seen.has(normalized)) return
    seen.add(normalized)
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

function formatPhoneForDisplay(value: string): string {
  const digits = value.replace(/\D/g, '')
  if (digits.length === 8) return `${digits.slice(0, 4)}-${digits.slice(4)}`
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
  if (source === 'openai') return 'OpenAI 형식 추론'
  if (source === 'ocr') return 'OCR 확인값'
  return '계좌번호 형식 후보'
}

function RouteDraftEditor({ route, draft }: { route: RouteRecommendation; draft?: RouteDraft }) {
  const fields = useMemo(() => draftFieldOrder(draft), [draft])
  const [fieldValues, setFieldValues] = useState<Record<string, string>>(() => draft?.fields ?? {})
  const [copyState, setCopyState] = useState<'idle' | 'success' | 'error'>('idle')

  useEffect(() => {
    setFieldValues(draft?.fields ?? {})
    setCopyState('idle')
  }, [draft])

  const copyText = [
    route.label,
    '',
    ...fields
      .filter(field => fieldValues[field]?.trim())
      .map(field => `- ${field}: ${fieldValues[field].trim()}`),
  ].join('\n')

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
      <p className={styles.routeDraftIntro}>{route.reasons[0] ?? '분석 결과와 무관하게 사용자가 직접 선택한 경로입니다. 필요한 내용을 확인해 작성할 수 있어요.'}</p>
      <p className={styles.routeDraftSubnote}>OCR·CaseFacts에서 확인된 값은 자동으로 채웠습니다. 원본 자료와 대조하고 빈 항목만 추가로 작성해주세요.</p>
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
      <div className={styles.routeMeta}>
        <span>판단 신뢰도 {Math.round(route.confidence * 100)}%</span>
        {route.contact && <span>{route.contact}</span>}
        {route.official_url && <a href={route.official_url} target="_blank" rel="noreferrer">공식 신고·상담 화면 열기 ↗</a>}
        <a href={route.source_url} target="_blank" rel="noreferrer">근거 확인 ↗</a>
      </div>
      <p role="status" aria-live="polite" className={styles.copyStatus}>
        {copyState === 'success' && '초안을 복사했습니다. 공식 기관 화면에서 사실관계를 확인한 뒤 제출하세요.'}
        {copyState === 'error' && '복사하지 못했습니다. 내용을 직접 선택해 복사해주세요.'}
      </p>
      <p className={styles.copyDisclaimer}>이 화면은 자동 제출하지 않습니다. AI 추천은 법률 판단이 아니며, 사용자가 최종 확인해야 합니다.</p>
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
  recipient: string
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
                      {candidate.bank}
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
                  <input type="text" inputMode="numeric" value={value.amount} onChange={event => onChange({ ...value, amount: event.target.value })} placeholder="금액을 직접 입력하세요" />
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
  const [transfer, setTransfer] = useState<TransferTreeValue>({ transferStatus: null, selectedAccountId: null, account: '', bank: '', occurredAt: '', amount: '', recipient: '' })
  const [narrative, setNarrative] = useState('')
  const [copyState, setCopyState] = useState<'idle' | 'success' | 'error'>('idle')
  const copyDraft = async () => {
    const lines = [
      route.label,
      '',
      `송금 여부: ${transfer.transferStatus === 'yes' ? 'O' : transfer.transferStatus === 'no' ? 'X' : '확인 필요'}`,
      ...(transfer.account ? [`사기 이용 의심 계좌번호: ${transfer.account}`] : []),
      ...(transfer.bank ? [`송금 금융회사: ${transfer.bank}`] : []),
      ...(transfer.occurredAt ? [`송금 시각: ${transfer.occurredAt}`] : []),
      ...(transfer.amount ? [`송금 금액: ${transfer.amount}`] : []),
      ...(transfer.recipient ? [`수취인: ${transfer.recipient}`] : []),
      ...(narrative.trim() ? [`피해 경위: ${narrative.trim()}`] : []),
    ].join('\n')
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
      <div className={styles.routeActions}>
        <span className={styles.fieldHint}>판단 신뢰도 {Math.round(route.confidence * 100)}%</span>
        {route.official_url && <a href={route.official_url} target="_blank" rel="noreferrer" className={styles.fieldHint}>공식 안내 열기 ↗</a>}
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
  const [transfer, setTransfer] = useState<TransferTreeValue>({ transferStatus: null, selectedAccountId: null, account: '', bank: '', occurredAt: '', amount: '', recipient: '' })
  const [narrative, setNarrative] = useState('')
  const [copyState, setCopyState] = useState<'idle' | 'success' | 'error'>('idle')

  const toggleMethod = (method: string) => {
    setMethods(current => current.includes(method) ? current.filter(item => item !== method) : [...current, method])
  }

  const copyDraft = async () => {
    const lines = [
      route.label,
      '',
      ...(methods.length > 0 ? [`접촉 방식: ${methods.join(' · ')}`] : []),
      ...(selectedPhone ? [`의심 전화번호: ${selectedPhone}`] : []),
      `송금 여부: ${transfer.transferStatus === 'yes' ? 'O' : transfer.transferStatus === 'no' ? 'X' : '확인 필요'}`,
      ...(transfer.account ? [`상대 계좌번호: ${transfer.account}`] : []),
      ...(transfer.bank ? [`은행: ${transfer.bank}`] : []),
      ...(transfer.occurredAt ? [`송금 시각: ${transfer.occurredAt}`] : []),
      ...(transfer.amount ? [`송금 금액: ${transfer.amount}`] : []),
      ...(transfer.recipient ? [`수취인: ${transfer.recipient}`] : []),
      ...(narrative.trim() ? [`피해 경위: ${narrative.trim()}`] : []),
    ].join('\n')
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
      <div className={styles.specialActions}><button type="button" className={styles.primaryAction} onClick={() => void copyDraft()}>1394 신고 자료 초안 복사</button></div>
      <p role="status" aria-live="polite" className={styles.copyStatus}>
        {copyState === 'success' && '초안을 복사했습니다. 1394 상담원에게 원본 자료와 함께 사실관계를 확인받으세요.'}
        {copyState === 'error' && '복사하지 못했습니다. 내용을 직접 선택해 복사해주세요.'}
      </p>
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
}: RouteRegistrationPanelProps) {
  const draftByRoute = new Map(drafts.map(draft => [draft.route_id, draft]))
  const activeRoute = routing.routes.find(route => route.route_id === activeRouteId)
  const selectedCount = routing.routes.filter(route => selectedRouteIds.has(route.route_id)).length

  return (
    <section aria-labelledby="registration-routes-title" style={{ marginBottom: 38 }}>
      <div className={styles.routeSummary}>
        <p className={styles.eyebrow}>분석 결과와 연결된 신고 자료</p>
        <h2 id="registration-routes-title">신고·상담 경로별로 준비하세요</h2>
        <p className={styles.routeSummaryText}>분석 결과에서 선택한 경로는 자동으로 준비 목록에 포함됩니다. 경로를 바꾸면 해당 기관에 필요한 자료 초안이 표시됩니다. 현재 {selectedCount}개 경로가 선택되어 있어요.</p>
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
              </button>
            )
          })}
        </div>
        <p className={styles.routeSummaryNote}>현재 보고 있는 경로를 다시 누르면 선택을 해제할 수 있습니다. 선택을 유지한 다른 경로는 연한 파랑색으로 표시됩니다.</p>
      </div>

      {activeRoute?.route_id === 'ECRM' ? ecrmContent : activeRoute?.route_id === 'FINANCIAL_PAYMENT_STOP' ? (
        <FinancePaymentStopDraftEditor route={activeRoute} analysis={analysis} />
      ) : activeRoute?.route_id === 'VOICE_PHISHING_1394' ? (
        <VoicePhishing1394DraftEditor route={activeRoute} analysis={analysis} />
      ) : activeRoute ? (
        <RouteDraftEditor route={activeRoute} draft={draftByRoute.get(activeRoute.route_id)} />
      ) : (
        <div className={styles.warningText}>위에서 준비할 신고·상담 경로를 선택해주세요.</div>
      )}
    </section>
  )
}
