'use client'

import { useEffect, useMemo, useRef, useState } from 'react'

import {
  requestReportDraft,
  type AnalysisResult,
  type GeneratedReportDraft,
  type ReportDraftFacts,
  type SituationType,
  type TransferCandidate,
} from '../lib/api'
import {
  countMaskedSensitiveData,
  createDamageReportDraft,
  createRegistrationSummary,
  EVIDENCE_OPTIONS,
  extractPhoneCandidates,
  type DamageReportInput,
  type RegistrationAnswers,
} from '../lib/registration-summary'
import styles from './RegistrationPanel.module.css'

export const ECRM_URL = 'https://ecrm.police.go.kr/minwon/main'
export const POLICE_FRAUD_HISTORY_URL = 'https://minwon24.police.go.kr/cvlcpt/cvlcptGdInfo.do?cvlcptId=MW-806'
export const POLICE_VOICE_PHISHING_URL = 'https://minwon24.police.go.kr/cvlcpt/cvlcptGdInfo.do?cvlcptId=MW-096'
export const POLICE_GENERAL_REPORT_URL = 'https://minwon24.police.go.kr/epeople/crimDclr.do'

const ECRM_IMAGE_MAX_BYTES = 1024 * 1024
const DRAFT_IMAGE_WIDTH = 1600
const DRAFT_IMAGE_HEIGHT = 2400
const DRAFT_IMAGE_PADDING = 96
const DRAFT_IMAGE_LINE_HEIGHT = 42

const EMPTY_REPORT_INPUT: DamageReportInput = {
  phone: '',
  email: '',
  account: '',
  bank: '',
  amount: '',
  occurredAt: '',
  serviceOrPlace: '',
  counterpartyIdentity: '',
  damageDetails: '',
  incidentNarrative: '',
  currentSituation: '',
  evidenceMaterials: [],
}

interface RegistrationPanelProps {
  active: boolean
  situation: SituationType
  channels: string[]
  answers: RegistrationAnswers
  answerNotes: Record<string, string>
  additionalInfo: Record<string, string>
  analysis: AnalysisResult | null
}

type OperationState = 'idle' | 'success' | 'error'
type TextInputKey = Exclude<keyof DamageReportInput, 'evidenceMaterials'>
type PhoneInputMode = 'ocr' | 'manual'
type DownloadFormat = 'jpg' | 'pdf'
type DraftGenerationState = 'idle' | 'loading' | 'ai' | 'fallback' | 'error'
type NarrativeField = 'damageDetails' | 'incidentNarrative' | 'currentSituation'

const NARRATIVE_SECTION_FIELDS: Record<keyof GeneratedReportDraft['sections'], NarrativeField> = {
  damage_details: 'damageDetails',
  incident_narrative: 'incidentNarrative',
  current_situation: 'currentSituation',
}

function toReportDraftFacts(input: DamageReportInput): ReportDraftFacts {
  return {
    phone: input.phone,
    email: input.email,
    account: input.account,
    bank: input.bank,
    amount: input.amount,
    occurred_at: input.occurredAt,
    service_or_place: input.serviceOrPlace,
    counterparty_identity: input.counterpartyIdentity,
    damage_details: input.damageDetails,
    incident_narrative: input.incidentNarrative,
    current_situation: input.currentSituation,
    evidence_materials: input.evidenceMaterials,
  }
}

function transferCandidateFields(candidate: TransferCandidate): Partial<DamageReportInput> {
  return {
    ...(candidate.account ? { account: candidate.account } : {}),
    ...(candidate.bank ? { bank: candidate.bank } : {}),
    ...(candidate.amount ? { amount: candidate.amount } : {}),
    ...(candidate.occurred_at ? { occurredAt: candidate.occurred_at } : {}),
    ...(candidate.counterparty ? { counterpartyIdentity: candidate.counterparty } : {}),
  }
}

function caseFactsTransferCandidates(analysis: AnalysisResult | null): TransferCandidate[] {
  if (!analysis?.case_facts) return []
  return analysis.case_facts.transactions
    .filter(transaction => transaction.transaction_type === 'transfer')
    .map((transaction, index) => {
      const evidence = analysis.case_facts?.evidence.find(
        item => item.evidence_id === transaction.source_evidence_id,
      )
      const value = (fact: { raw_value?: string; normalized_value?: string } | null | undefined) =>
        fact?.raw_value || fact?.normalized_value || null
      return {
        id: `case-fact-transfer-${transaction.source_evidence_id}-${index}`,
        source_filename: evidence?.filename ?? '정규화된 사건자료',
        bank: value(transaction.receiving_financial_company),
        account: value(transaction.account),
        amount: value(transaction.amount),
        occurred_at: value(transaction.occurred_at),
        counterparty: value(transaction.counterparty),
        counterparty_kind: 'person',
        counterparty_verification: 'not_checked',
        evidence_lines: evidence?.text ? [evidence.text] : [],
        confidence: transaction.confidence,
      } satisfies TransferCandidate
    })
}

function ExternalRegistrationLink({
  href,
  disabled,
  children,
}: {
  href: string
  disabled: boolean
  children: string
}) {
  return (
    <a
      href={disabled ? undefined : href}
      target="_blank"
      rel="noopener noreferrer"
      role="button"
      aria-disabled={disabled}
      tabIndex={disabled ? -1 : 0}
      className={`${styles.externalLink} ${disabled ? styles.externalLinkDisabled : ''}`}
      onClick={event => {
        if (disabled) event.preventDefault()
      }}
    >
      {children}
      <span aria-hidden="true">↗</span>
    </a>
  )
}

function localDateStamp(date: Date): string {
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${year}${month}${day}`
}

function wrapDraftText(
  context: CanvasRenderingContext2D,
  text: string,
  maxWidth: number,
): string[] {
  const wrapped: string[] = []

  text.split('\n').forEach(rawLine => {
    if (!rawLine) {
      wrapped.push('')
      return
    }

    let currentLine = ''
    Array.from(rawLine).forEach(character => {
      const candidate = `${currentLine}${character}`
      if (currentLine && context.measureText(candidate).width > maxWidth) {
        wrapped.push(currentLine.trimEnd())
        currentLine = character.trimStart()
      } else {
        currentLine = candidate
      }
    })
    wrapped.push(currentLine)
  })

  return wrapped
}

function canvasToJpeg(canvas: HTMLCanvasElement, quality: number): Promise<Blob> {
  return new Promise((resolve, reject) => {
    canvas.toBlob(blob => {
      if (blob) resolve(blob)
      else reject(new Error('Draft image generation failed'))
    }, 'image/jpeg', quality)
  })
}

async function createEcrmDraftImages(text: string): Promise<Blob[]> {
  await document.fonts?.ready
  const measurementCanvas = document.createElement('canvas')
  const measurementContext = measurementCanvas.getContext('2d')
  if (!measurementContext) throw new Error('Canvas is unavailable')

  measurementContext.font = '26px "Noto Sans KR", "Apple SD Gothic Neo", sans-serif'
  const contentWidth = DRAFT_IMAGE_WIDTH - DRAFT_IMAGE_PADDING * 2
  const lines = wrapDraftText(measurementContext, text, contentWidth)
  const linesPerPage = Math.floor(
    (DRAFT_IMAGE_HEIGHT - DRAFT_IMAGE_PADDING * 2 - 54) / DRAFT_IMAGE_LINE_HEIGHT,
  )
  const totalPages = Math.max(1, Math.ceil(lines.length / linesPerPage))
  const blobs: Blob[] = []

  for (let pageIndex = 0; pageIndex < totalPages; pageIndex += 1) {
    const canvas = document.createElement('canvas')
    canvas.width = DRAFT_IMAGE_WIDTH
    canvas.height = DRAFT_IMAGE_HEIGHT
    const context = canvas.getContext('2d')
    if (!context) throw new Error('Canvas is unavailable')

    context.fillStyle = '#ffffff'
    context.fillRect(0, 0, canvas.width, canvas.height)
    context.fillStyle = '#0f1923'
    context.font = '26px "Noto Sans KR", "Apple SD Gothic Neo", sans-serif'
    context.textBaseline = 'top'

    const pageLines = lines.slice(pageIndex * linesPerPage, (pageIndex + 1) * linesPerPage)
    pageLines.forEach((line, lineIndex) => {
      context.fillText(
        line,
        DRAFT_IMAGE_PADDING,
        DRAFT_IMAGE_PADDING + lineIndex * DRAFT_IMAGE_LINE_HEIGHT,
      )
    })

    context.fillStyle = '#64748b'
    context.font = '22px "Noto Sans KR", "Apple SD Gothic Neo", sans-serif'
    context.textAlign = 'right'
    context.fillText(
      `금융 SOS 참고 초안 · ${pageIndex + 1}/${totalPages}`,
      DRAFT_IMAGE_WIDTH - DRAFT_IMAGE_PADDING,
      DRAFT_IMAGE_HEIGHT - DRAFT_IMAGE_PADDING,
    )

    let blob: Blob | null = null
    for (const quality of [0.92, 0.86, 0.8, 0.72, 0.64]) {
      const candidate = await canvasToJpeg(canvas, quality)
      if (candidate.size <= ECRM_IMAGE_MAX_BYTES) {
        blob = candidate
        break
      }
    }
    if (!blob) throw new Error('Draft image exceeds ECRM file size limit')
    blobs.push(blob)
  }

  return blobs
}

async function createDraftPdf(jpegBlobs: Blob[]): Promise<Blob> {
  const { PDFDocument } = await import('pdf-lib')
  const pdfDocument = await PDFDocument.create()
  const pageWidth = 595.28
  const pageHeight = 841.89
  const margin = 32

  for (const blob of jpegBlobs) {
    const jpeg = await pdfDocument.embedJpg(new Uint8Array(await blob.arrayBuffer()))
    const scale = Math.min(
      (pageWidth - margin * 2) / jpeg.width,
      (pageHeight - margin * 2) / jpeg.height,
    )
    const width = jpeg.width * scale
    const height = jpeg.height * scale
    const page = pdfDocument.addPage([pageWidth, pageHeight])
    page.drawImage(jpeg, {
      x: (pageWidth - width) / 2,
      y: (pageHeight - height) / 2,
      width,
      height,
    })
  }

  const bytes = await pdfDocument.save()
  return new Blob([new Uint8Array(bytes).buffer], { type: 'application/pdf' })
}

function triggerDownload(blob: Blob, filename: string) {
  const objectUrl = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = objectUrl
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  window.setTimeout(() => URL.revokeObjectURL(objectUrl), 1_000)
}

export default function RegistrationPanel({
  active,
  situation,
  channels,
  answers,
  answerNotes,
  additionalInfo,
  analysis,
}: RegistrationPanelProps) {
  const [reportInput, setReportInput] = useState<DamageReportInput>(EMPTY_REPORT_INPUT)
  const [selectedTransferId, setSelectedTransferId] = useState<string | null>(null)
  const [parsedFields, setParsedFields] = useState<Set<TextInputKey>>(new Set())
  const [generatedFields, setGeneratedFields] = useState<Set<NarrativeField>>(new Set())
  const [draftGenerationState, setDraftGenerationState] = useState<DraftGenerationState>('idle')
  const [draftGenerationNotice, setDraftGenerationNotice] = useState('')
  const [hasAcceptedId, setHasAcceptedId] = useState(false)
  const [phoneInputMode, setPhoneInputMode] = useState<PhoneInputMode>('ocr')
  const [counterpartyConfirmed, setCounterpartyConfirmed] = useState(false)
  const [reviewConfirmed, setReviewConfirmed] = useState(false)
  const [copyState, setCopyState] = useState<OperationState>('idle')
  const [downloadState, setDownloadState] = useState<OperationState>('idle')
  const [downloadPageCount, setDownloadPageCount] = useState(0)
  const [downloadFormat, setDownloadFormat] = useState<DownloadFormat | null>(null)
  const [previewOpen, setPreviewOpen] = useState(false)
  const [previewConfirmed, setPreviewConfirmed] = useState(false)
  const initialDraftRequestedRef = useRef(false)
  const draftRequestIdRef = useRef(0)

  const preparation = useMemo(() => createRegistrationSummary(answers), [answers])
  const sensitiveDetections = useMemo(
    () => countMaskedSensitiveData(analysis?.ocr_text),
    [analysis?.ocr_text],
  )
  const phoneCandidates = useMemo(
    () => extractPhoneCandidates(analysis?.display_ocr_text),
    [analysis?.display_ocr_text],
  )
  const transferCandidates = analysis?.transfer_candidates?.length
    ? analysis.transfer_candidates
    : caseFactsTransferCandidates(analysis)
  const failedOcrDocuments = (analysis?.ocr_documents ?? []).filter(document => document.status === 'error')
  const reportDraft = useMemo(
    () => createDamageReportDraft(answers, reportInput),
    [answers, reportInput],
  )
  const externalLinksEnabled = counterpartyConfirmed && reviewConfirmed

  const resetDraftConfirmation = () => {
    setPreviewConfirmed(false)
    setCopyState('idle')
    setDownloadState('idle')
    setDownloadPageCount(0)
    setDownloadFormat(null)
  }

  const updateReportInput = (key: TextInputKey, value: string) => {
    setReportInput(current => ({ ...current, [key]: value }))
    setParsedFields(current => {
      const next = new Set(current)
      next.delete(key)
      return next
    })
    if (Object.values(NARRATIVE_SECTION_FIELDS).includes(key as NarrativeField)) {
      setGeneratedFields(current => {
        const next = new Set(current)
        next.delete(key as NarrativeField)
        return next
      })
    }
    resetDraftConfirmation()
  }

  const requestGeneratedDraft = async (factsInput: DamageReportInput = reportInput) => {
    const requestId = draftRequestIdRef.current + 1
    draftRequestIdRef.current = requestId
    setDraftGenerationState('loading')
    setDraftGenerationNotice('')
    const result = await requestReportDraft({
      situation,
      channels,
      answers,
      answerNotes,
      additionalInfo,
      facts: toReportDraftFacts(factsInput),
    })
    if (draftRequestIdRef.current !== requestId) return
    if (!result) {
      setDraftGenerationState('error')
      setDraftGenerationNotice('AI 초안을 불러오지 못했습니다. 아래 입력란은 계속 직접 작성할 수 있습니다.')
      return
    }

    const nextGeneratedFields = new Set<NarrativeField>()
    const generatedUpdates: Partial<Pick<DamageReportInput, NarrativeField>> = {}
    Object.entries(NARRATIVE_SECTION_FIELDS).forEach(([section, field]) => {
      const generatedValue = result.sections[section as keyof GeneratedReportDraft['sections']].trim()
      if (!generatedValue) return
      if (!reportInput[field].trim() || generatedFields.has(field)) {
        generatedUpdates[field] = generatedValue
        nextGeneratedFields.add(field)
      }
    })
    setReportInput(current => ({ ...current, ...generatedUpdates }))
    setGeneratedFields(current => new Set([...current, ...nextGeneratedFields]))
    setDraftGenerationState(result.generation_mode)
    setDraftGenerationNotice(result.notice)
    resetDraftConfirmation()
  }

  const applyTransferCandidate = (candidate: TransferCandidate) => {
    const candidateFields = transferCandidateFields(candidate)
    const nextInput = { ...reportInput, ...candidateFields }
    setReportInput(nextInput)
    setSelectedTransferId(candidate.id)
    setParsedFields(new Set(Object.keys(candidateFields) as TextInputKey[]))
    resetDraftConfirmation()
    void requestGeneratedDraft(nextInput)
  }

  useEffect(() => {
    if (!active || initialDraftRequestedRef.current) return
    initialDraftRequestedRef.current = true
    void requestGeneratedDraft()
    // The first request intentionally runs only when the registration tab is
    // opened. Later fact changes are handled by candidate selection or retry.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [active])

  const fieldLabel = (label: string, key: TextInputKey, optional = false) => (
    <span>
      {label} {optional && <em>선택</em>}{' '}
      {parsedFields.has(key) && <small className={styles.fieldSourceBadge}>OCR 선택값</small>}
      {generatedFields.has(key as NarrativeField) && <small className={styles.aiSourceBadge}>AI 초안</small>}
    </span>
  )

  const toggleEvidence = (evidence: string) => {
    setReportInput(current => ({
      ...current,
      evidenceMaterials: current.evidenceMaterials.includes(evidence)
        ? current.evidenceMaterials.filter(item => item !== evidence)
        : [...current.evidenceMaterials, evidence],
    }))
    resetDraftConfirmation()
  }

  const copyDraft = async () => {
    setCopyState('idle')
    try {
      if (!navigator.clipboard?.writeText) throw new Error('Clipboard API unavailable')
      await navigator.clipboard.writeText(reportDraft.text)
      setCopyState('success')
    } catch {
      setCopyState('error')
    }
  }

  const openPreview = () => {
    setPreviewOpen(true)
    setPreviewConfirmed(false)
    setDownloadState('idle')
  }

  const downloadDraft = async (format: DownloadFormat) => {
    if (!previewOpen || !previewConfirmed) return

    setDownloadState('idle')
    setDownloadPageCount(0)
    setDownloadFormat(format)
    try {
      const blobs = await createEcrmDraftImages(reportDraft.text)
      const dateStamp = localDateStamp(new Date())

      if (format === 'jpg') {
        blobs.forEach((blob, pageIndex) => {
          const pageSuffix = blobs.length > 1 ? `_${pageIndex + 1}` : ''
          triggerDownload(
            blob,
            `금융SOS_ECRM_기타첨부_피해진술초안_${dateStamp}${pageSuffix}.jpg`,
          )
        })
      } else {
        const pdf = await createDraftPdf(blobs)
        triggerDownload(pdf, `금융SOS_피해진술초안_${dateStamp}.pdf`)
      }

      setDownloadPageCount(blobs.length)
      setDownloadState('success')
    } catch {
      setDownloadState('error')
    }
  }

  return (
    <div className={styles.panel}>
      <section className={styles.hero} aria-labelledby="registration-title">
        <p className={styles.eyebrow}>피해 등록 준비</p>
        <h2 id="registration-title">공식 사이트에서 직접 등록·신고할 내용을 정리하세요</h2>
        <p>
          이 기능은 경찰에 자동으로 접수하지 않습니다. 아래 내용을 확인하고 신고 초안을 내려받은 뒤, 피해자가 경찰청 공식 사이트에서 직접 신고해야 합니다.
        </p>
      </section>

      <section className={styles.section} aria-labelledby="preparation-title">
        <div className={styles.sectionHeading}>
          <div>
            <p className={styles.stepLabel}>1. 신고 전 준비할 자료</p>
            <h3 id="preparation-title">ECRM 신고에 필요한 자료</h3>
          </div>
        </div>
        <p className={styles.helperText}>
          아래 자료를 미리 준비하면 ECRM 입력과 경찰서 방문을 수월하게 진행할 수 있습니다. 준비 안내일 뿐, 신고 초안에 자동으로 포함되지는 않습니다.
        </p>
        <div className={styles.identityMaterial}>
          <div>
            <strong>본인 확인용 신분증이 필요합니다</strong>
            <p>사용 가능: 주민등록증, 운전면허증, 외국인등록증, 여권, 주민등록등본</p>
          </div>
          <label>
            <input
              type="checkbox"
              checked={hasAcceptedId}
              onChange={event => setHasAcceptedId(event.target.checked)}
            />
            <span>사용 가능한 신분증을 가지고 있어요</span>
          </label>
        </div>
        <ol className={styles.preparationMaterials}>
          {preparation.evidenceChecklist.map(item => <li key={item}>{item}</li>)}
        </ol>
        <div className={styles.uploadRules}>
          <h4>ECRM 첨부 화면에서 확인할 내용</h4>
          <ul>
            <li>신분증은 ECRM의 QR 본인인증 안내에 따라 촬영하며, 휴대 여부만 미리 확인하면 됩니다.</li>
            <li>이체 내역서는 ECRM 증거자료 화면의 ‘첨부방법 안내’에서 공통·카카오페이·토스별 방법을 확인할 수 있습니다.</li>
            <li>신분증과 증거자료는 각각 1MB 이하의 PNG·JPG·JPEG·BMP 이미지로 준비합니다.</li>
            <li>증거자료는 최대 70개이며, 이미지 크기는 3000×3000 이하·너비 200px 이상이어야 합니다.</li>
            <li>증거자료는 올린 순서대로 진술서에 첨부되므로 시간순으로 파일명을 정리해두세요.</li>
          </ul>
          <a className={styles.inlineLink} href={ECRM_URL} target="_blank" rel="noopener noreferrer">
            ECRM에서 신분증 인증·이체내역 첨부방법 확인 <span aria-hidden="true">↗</span>
          </a>
        </div>
      </section>

      <section className={styles.maskingNotice} aria-labelledby="masking-title">
        <div className={styles.noticeIcon} aria-hidden="true">🔒</div>
        <div>
          <h3 id="masking-title">민감정보 감지 안내</h3>
          {sensitiveDetections.length > 0 ? (
            <ul>
              {sensitiveDetections.map(item => <li key={item.id}>{item.message}</li>)}
            </ul>
          ) : (
            <p>
              현재 OCR 텍스트에서 마스킹 대상 형식을 확인하지 못했습니다. 이미지 품질이나 표시 형식에 따라 일부 정보를 읽지 못할 수 있으므로 원본 이미지를 직접 확인해주세요.
            </p>
          )}
          <p className={styles.noticeDetail}>
            분석용 텍스트에서는 민감정보를 가립니다. 원본 OCR에서 묶은 이체 내역은 아래 후보 중 사용자가 선택한 경우에만 신고 폼에 반영됩니다.
          </p>
        </div>
      </section>

      <section className={styles.section} aria-labelledby="facts-title">
        <div className={styles.sectionHeading}>
          <div>
            <p className={styles.stepLabel}>2. 피해 사실 직접 확인</p>
            <h3 id="facts-title">직접 확인한 내용만 입력해주세요</h3>
          </div>
        </div>
        <p className={styles.helperText}>
          OCR 이체 내역은 후보를 선택해야만 입력됩니다. 선택한 값도 원본과 비교한 뒤 자유롭게 수정할 수 있으며, 홈으로 돌아가거나 처음부터 다시 시작하면 삭제됩니다.
        </p>

        <div className={styles.transferReview} aria-labelledby="transfer-review-title">
          <div className={styles.transferReviewHeading}>
            <div>
              <span className={styles.autoBadge}>OCR 파싱 결과</span>
              <h4 id="transfer-review-title">사용할 이체 내역을 선택해주세요</h4>
            </div>
            <strong>{transferCandidates.length}개 후보</strong>
          </div>
          <p>
            같은 이미지에서 가까이 표시된 계좌·은행·금액·일시·받는 사람을 한 묶음으로 보여드려요. 선택 전 원본 이미지와 반드시 비교해주세요.
          </p>
          {transferCandidates.length > 0 ? (
            <div className={styles.transferCandidateGrid}>
              {transferCandidates.map((candidate, index) => {
                const selected = candidate.id === selectedTransferId
                const businessNeedsReview = candidate.counterparty_kind === 'unverified_business'
                  || candidate.counterparty_kind === 'known_business'
                return (
                  <article
                    key={candidate.id}
                    className={`${styles.transferCandidate} ${selected ? styles.transferCandidateSelected : ''}`}
                  >
                    <div className={styles.transferCandidateTitle}>
                      <strong>이체 내역 후보 {index + 1}</strong>
                      <span>{candidate.source_filename}</span>
                    </div>
                    <dl>
                      {candidate.counterparty && <><dt>받는 사람</dt><dd>{candidate.counterparty}</dd></>}
                      {candidate.bank && <><dt>은행</dt><dd>{candidate.bank}</dd></>}
                      {candidate.account && <><dt>계좌번호</dt><dd>{candidate.account}</dd></>}
                      {candidate.amount && <><dt>금액</dt><dd>{candidate.amount}</dd></>}
                      {candidate.occurred_at && <><dt>이체 일시</dt><dd>{candidate.occurred_at.replace('T', ' ')}</dd></>}
                    </dl>
                    {businessNeedsReview && (
                      <p className={styles.businessReviewNote}>
                        {candidate.counterparty_verification === 'unverified'
                          ? '업체명 형태이지만 네이버 검색에서 공식 업체로 명확히 확인되지 않아 후보에 포함했어요.'
                          : candidate.counterparty_verification === 'unavailable'
                            ? '업체명 형태이며 네이버 검색을 완료하지 못해 후보에서 제외하지 않았어요.'
                            : '업체명 형태이지만 외부 검색으로 확정하지 않아 확인 후보에 포함했어요.'}
                      </p>
                    )}
                    <button
                      type="button"
                      aria-pressed={selected}
                      onClick={() => applyTransferCandidate(candidate)}
                    >
                      {selected ? '선택한 내역 · 다시 반영' : '이 내역을 신고 폼에 반영'}
                    </button>
                  </article>
                )
              })}
            </div>
          ) : (
            <p className={styles.noTransferCandidate}>
              확실하게 묶을 수 있는 이체 내역을 찾지 못했습니다. 아래 항목을 원본을 보며 직접 입력해주세요.
            </p>
          )}
          {failedOcrDocuments.length > 0 && (
            <div className={styles.partialOcrWarning} role="status">
              {failedOcrDocuments.length}개 이미지는 글자를 읽지 못했습니다. 나머지 결과만 표시했으며 직접 입력은 계속 사용할 수 있습니다.
            </div>
          )}
        </div>

        <div className={styles.formGrid}>
          <label className={styles.fullWidth}>
            <span>거래·연락이 이루어진 서비스 또는 장소</span>
            <input
              type="text"
              autoComplete="off"
              value={reportInput.serviceOrPlace}
              onChange={event => updateReportInput('serviceOrPlace', event.target.value)}
              placeholder="예: 중고거래 앱, 메신저, 전화, OO은행 앱"
            />
          </label>
          <label className={styles.fullWidth}>
            {fieldLabel('상대방 이름·닉네임·아이디', 'counterpartyIdentity')}
            <input
              type="text"
              autoComplete="off"
              value={reportInput.counterpartyIdentity}
              onChange={event => updateReportInput('counterpartyIdentity', event.target.value)}
              placeholder="직접 확인한 이름·닉네임·아이디"
            />
          </label>
          <fieldset className={`${styles.phoneField} ${styles.fullWidth}`}>
            <legend>상대방 전화번호</legend>
            <div className={styles.phoneModeOptions}>
              <label>
                <input
                  type="radio"
                  name="phone-input-mode"
                  value="ocr"
                  checked={phoneInputMode === 'ocr'}
                  onChange={() => setPhoneInputMode('ocr')}
                />
                <span>OCR에서 불러오기</span>
              </label>
              <label>
                <input
                  type="radio"
                  name="phone-input-mode"
                  value="manual"
                  checked={phoneInputMode === 'manual'}
                  onChange={() => setPhoneInputMode('manual')}
                />
                <span>직접 입력하기</span>
              </label>
            </div>
            {phoneInputMode === 'ocr' ? (
              <div className={styles.phoneCandidateArea}>
                {phoneCandidates.length > 0 ? (
                  <>
                    <p>OCR에서 찾은 번호 중 상대방 번호를 직접 선택해주세요.</p>
                    <div className={styles.phoneCandidates}>
                      {phoneCandidates.map(phone => (
                        <button
                          type="button"
                          key={phone}
                          aria-pressed={reportInput.phone === phone}
                          onClick={() => updateReportInput('phone', phone)}
                        >
                          {phone}
                        </button>
                      ))}
                    </div>
                  </>
                ) : (
                  <p>OCR에서 전화번호를 찾지 못했습니다. ‘직접 입력하기’를 선택해주세요.</p>
                )}
                <small>선택한 번호가 피해자 본인이 아닌 상대방 번호인지 원본과 대조해야 합니다.</small>
              </div>
            ) : (
              <label className={styles.manualPhoneInput}>
                <span className={styles.visuallyHidden}>상대방 전화번호 직접 입력</span>
                <input
                  type="tel"
                  inputMode="tel"
                  autoComplete="off"
                  value={reportInput.phone}
                  onChange={event => updateReportInput('phone', event.target.value)}
                  placeholder="직접 확인한 상대방 전화번호"
                />
              </label>
            )}
          </fieldset>
          <label>
            <span>상대방 이메일 <em>선택</em></span>
            <input
              type="email"
              autoComplete="off"
              value={reportInput.email}
              onChange={event => updateReportInput('email', event.target.value)}
              placeholder="직접 확인한 경우에만 입력"
            />
          </label>
          <label>
            {fieldLabel('상대방 계좌번호', 'account')}
            <input
              type="text"
              inputMode="numeric"
              autoComplete="off"
              value={reportInput.account}
              onChange={event => updateReportInput('account', event.target.value)}
              placeholder="직접 확인한 경우에만 입력"
            />
          </label>
          <label>
            {fieldLabel('은행명', 'bank', true)}
            <input
              type="text"
              autoComplete="off"
              value={reportInput.bank}
              onChange={event => updateReportInput('bank', event.target.value)}
              placeholder="예: OO은행"
            />
          </label>
          <label>
            {fieldLabel('피해금액', 'amount')}
            <input
              type="text"
              inputMode="numeric"
              autoComplete="off"
              value={reportInput.amount}
              onChange={event => updateReportInput('amount', event.target.value)}
              placeholder="예: 500,000원"
            />
          </label>
          <label className={styles.fullWidth}>
            {fieldLabel('피해 일시', 'occurredAt')}
            <input
              type="datetime-local"
              value={reportInput.occurredAt}
              onChange={event => updateReportInput('occurredAt', event.target.value)}
            />
          </label>
          <div className={`${styles.draftGenerator} ${styles.fullWidth}`}>
            <div>
              <strong>확인된 정보로 개괄식 초안 작성</strong>
              <p>
                선택 답변과 직접 입력한 설명, 선택한 OCR 이체 내역만 사용합니다. 계좌번호·연락처 등은 대체 표시로 전송하고 서버에서 원래 값으로 되돌립니다.
              </p>
            </div>
            <button
              type="button"
              className={styles.secondaryButton}
              disabled={draftGenerationState === 'loading'}
              onClick={() => void requestGeneratedDraft()}
            >
              {draftGenerationState === 'loading' ? '초안 작성 중…' : '확인된 정보로 다시 작성'}
            </button>
            <p className={styles.draftGenerationStatus} role="status" aria-live="polite">
              {draftGenerationNotice}
            </p>
          </div>
          <label className={styles.fullWidth}>
            {fieldLabel('구체적인 피해 내역', 'damageDetails')}
            <textarea
              rows={4}
              maxLength={600}
              value={reportInput.damageDetails}
              onChange={event => updateReportInput('damageDetails', event.target.value)}
              placeholder="예: 유형·피해 금액·전달한 정보·손실 내용을 항목별로 작성해주세요."
            />
          </label>
          <label className={styles.fullWidth}>
            {fieldLabel('피해 발생·진행 경위', 'incidentNarrative')}
            <textarea
              rows={6}
              maxLength={1_500}
              value={reportInput.incidentNarrative}
              onChange={event => updateReportInput('incidentNarrative', event.target.value)}
              placeholder="예: 접촉 경로·상대방 요구·내가 한 행동·피해 발생 순서를 항목별로 작성해주세요."
            />
          </label>
          <label className={styles.fullWidth}>
            {fieldLabel('피해 후 현재 상황', 'currentSituation', true)}
            <textarea
              rows={4}
              maxLength={600}
              value={reportInput.currentSituation}
              onChange={event => updateReportInput('currentSituation', event.target.value)}
              placeholder="추가 연락, 연락 두절, 미배송, 계정·기기 이상 등 현재 확인한 상황을 작성해주세요."
            />
          </label>
        </div>

        <fieldset className={styles.evidenceChoices}>
          <legend>현재 보유한 증거자료</legend>
          <p>실제로 보유하거나 제출할 수 있는 자료만 선택해주세요.</p>
          <div>
            {EVIDENCE_OPTIONS.map(evidence => (
              <label key={evidence}>
                <input
                  type="checkbox"
                  checked={reportInput.evidenceMaterials.includes(evidence)}
                  onChange={() => toggleEvidence(evidence)}
                />
                <span>{evidence}</span>
              </label>
            ))}
          </div>
        </fieldset>
      </section>

      <section className={styles.section} aria-labelledby="draft-title">
        <div className={styles.sectionHeading}>
          <div>
            <p className={styles.stepLabel}>3. ECRM 피해 진술 초안</p>
            <h3 id="draft-title">육하원칙에 맞춘 내용을 확인하고 JPG 또는 PDF로 내려받으세요</h3>
          </div>
          <button type="button" className={styles.secondaryButton} onClick={copyDraft}>
            ECRM 입력용 초안 복사
          </button>
        </div>
        <p className={styles.helperText}>
          ECRM이 안내하는 상대방 정보·피해 일시·피해 장소·피해 내역·범죄 피해 과정 순서로 정리합니다. 분석 위험도, 원본 이미지, OCR 원문은 포함하지 않습니다.
        </p>
        <div className={styles.attachmentRoute}>
          <strong>다운로드 후 첨부 위치</strong>
          <span>ECRM 증거자료 첨부 → ③ 기타 첨부(게시물 등)</span>
          <small>ECRM에는 JPG를 첨부하세요. PDF는 보관·출력용이며, 어떤 파일을 내려받아도 ECRM 내용 입력란은 직접 작성해야 합니다.</small>
        </div>
        <p className={styles.operationStatus} role="status" aria-live="polite">
          {copyState === 'success' && 'ECRM 입력용 초안을 클립보드에 복사했습니다.'}
          {copyState === 'error' && '복사하지 못했습니다. 브라우저 권한을 확인한 뒤 다시 시도해주세요.'}
        </p>

        <button type="button" className={styles.secondaryButton} onClick={openPreview}>
          ECRM 피해 진술 초안 미리보기
        </button>

        {previewOpen && (
          <div className={styles.preview}>
            <div className={styles.previewHeading}>
              <h4>ECRM 사이버사기 피해 진술 참고 초안</h4>
              <button
                type="button"
                onClick={() => {
                  setPreviewOpen(false)
                  setPreviewConfirmed(false)
                }}
              >
                닫기
              </button>
            </div>
            <div className={styles.draftNotice}>
              <strong>제출 전 확인</strong>
              <p>
                사실과 다른 내용이 없는지 확인하고 필요한 부분을 직접 보완해주세요. 확인 후 ECRM 첨부용 JPG 또는 보관·출력용 PDF를 생성할 수 있습니다.
              </p>
              {reportDraft.missingFields.length > 0 ? (
                <p><strong>빠진 핵심 항목:</strong> {reportDraft.missingFields.join(', ')}</p>
              ) : (
                <p>핵심 입력 항목이 모두 작성되었습니다. 그래도 사실관계를 한 번 더 확인해주세요.</p>
              )}
            </div>
            <pre>{reportDraft.text}</pre>
            <label className={styles.includeOption}>
              <input
                type="checkbox"
                checked={previewConfirmed}
                onChange={event => setPreviewConfirmed(event.target.checked)}
              />
              <span>미리보기의 사실관계와 누락 항목을 확인했으며 이 내용으로 파일을 생성합니다.</span>
            </label>
            <div className={styles.downloadActions}>
              <button
                type="button"
                className={styles.primaryButton}
                disabled={!previewConfirmed}
                onClick={() => downloadDraft('jpg')}
              >
                ECRM 첨부용 JPG 다운로드
              </button>
              <button
                type="button"
                className={styles.secondaryButton}
                disabled={!previewConfirmed}
                onClick={() => downloadDraft('pdf')}
              >
                보관·출력용 PDF 다운로드
              </button>
            </div>
            <p className={styles.formatNote}>ECRM은 이미지 파일만 받으므로 PDF는 ECRM에 첨부하지 마세요.</p>
          </div>
        )}

        <p className={styles.operationStatus} role="status" aria-live="polite">
          {downloadState === 'success' && downloadFormat === 'jpg' && `ECRM 첨부용 JPG ${downloadPageCount}개를 생성했습니다. 증거자료 첨부 화면의 ③ 기타 첨부(게시물 등)에 올려주세요.`}
          {downloadState === 'success' && downloadFormat === 'pdf' && `보관·출력용 PDF 1개를 생성했습니다(총 ${downloadPageCount}쪽). ECRM 첨부에는 JPG를 사용해주세요.`}
          {downloadState === 'error' && '파일을 만들지 못했습니다. 입력 내용을 줄이거나 브라우저 다운로드 설정을 확인한 뒤 다시 시도해주세요.'}
        </p>
      </section>

      <section className={styles.section} aria-labelledby="official-sites-title">
        <div className={styles.sectionHeading}>
          <div>
            <p className={styles.stepLabel}>4. 경찰청 공식 사이트에서 직접 신고·조회</p>
            <h3 id="official-sites-title">초안과 증거자료를 준비한 뒤 이동하세요</h3>
          </div>
        </div>

        <div className={styles.serviceGrid}>
          <article className={styles.serviceCard}>
            <span className={styles.serviceBadge}>경찰 신고</span>
            <h4>경찰 ECRM 사이버범죄 신고</h4>
            <ul>
              <li>온라인 신고는 실제 피해자가 직접 진행해야 합니다.</li>
              <li>사용 가능한 신분증·이체내역서·대화내역과 내려받은 초안 JPG를 준비하세요.</li>
              <li>초안 JPG는 증거자료 첨부 화면의 ③ 기타 첨부(게시물 등)에 올립니다.</li>
              <li>온라인 접수 후 원칙적으로 경찰서에 직접 방문해 임시 접수번호를 알려주고 진술해야 합니다.</li>
              <li>조건을 충족한 다중피해 사이버사기는 시스템 안내에 따라 방문이 생략될 수 있지만, 담당 수사관이 출석을 요청할 수 있습니다.</li>
            </ul>
            <ExternalRegistrationLink href={ECRM_URL} disabled={!externalLinksEnabled}>
              경찰 ECRM에서 직접 신고
            </ExternalRegistrationLink>
          </article>

          <article className={styles.serviceCard}>
            <span className={styles.serviceBadge}>공공 신고이력 조회</span>
            <h4>경찰민원24 사이버 사기 피해신고 이력조회</h4>
            <p>
              전화번호·계좌번호·이메일을 최근 3개월 동안 3회 이상 경찰에 신고된 정보와 비교합니다. 조회 결과가 없더라도 안전하다는 뜻은 아닙니다.
            </p>
            <ExternalRegistrationLink href={POLICE_FRAUD_HISTORY_URL} disabled={!externalLinksEnabled}>
              경찰민원24에서 신고이력 조회
            </ExternalRegistrationLink>
          </article>

          <article className={`${styles.serviceCard} ${styles.serviceCardWide}`}>
            <span className={styles.serviceBadge}>보이스피싱·일반사건</span>
            <h4>ECRM 대상이 아닌 사건은 경찰민원24에서 신고하세요</h4>
            <p>
              ECRM에서 보이스피싱 또는 폭행·협박처럼 오프라인에서 발생한 일반사건으로 안내된 경우 경찰민원24의 해당 신고 경로를 이용하세요. 신고 방법은 경찰민원콜센터 182에서도 안내받을 수 있습니다.
            </p>
            <div className={styles.externalLinkGroup}>
              <ExternalRegistrationLink href={POLICE_VOICE_PHISHING_URL} disabled={!externalLinksEnabled}>
                보이스피싱 신고 안내
              </ExternalRegistrationLink>
              <ExternalRegistrationLink href={POLICE_GENERAL_REPORT_URL} disabled={!externalLinksEnabled}>
                경찰민원24 일반범죄 신고
              </ExternalRegistrationLink>
            </div>
          </article>
        </div>

        <fieldset className={styles.confirmations}>
          <legend>경찰청 사이트로 이동하기 전 확인</legend>
          <label>
            <input
              type="checkbox"
              checked={counterpartyConfirmed}
              onChange={event => setCounterpartyConfirmed(event.target.checked)}
            />
            <span>입력한 전화번호·계좌번호·이메일이 피해자 본인이 아닌 상대방 정보인지 확인했습니다.</span>
          </label>
          <label>
            <input
              type="checkbox"
              checked={reviewConfirmed}
              onChange={event => setReviewConfirmed(event.target.checked)}
            />
            <span>경찰청 사이트에 입력·제출하기 전 사실관계와 첨부파일을 다시 확인하겠습니다.</span>
          </label>
          <p aria-live="polite">
            {externalLinksEnabled
              ? '확인이 완료되었습니다. 경찰청 사이트에서 내용을 다시 검토하고 직접 신고·조회해주세요.'
              : '두 항목을 모두 확인하면 경찰청 공식 사이트 이동 버튼이 활성화됩니다.'}
          </p>
        </fieldset>
      </section>

      <section className={styles.contacts} aria-labelledby="contacts-title">
        <div>
          <p className={styles.stepLabel}>공식 연락처</p>
          <h3 id="contacts-title">피해 상황에 맞는 공식기관에 연락하세요</h3>
          <p className={styles.contactsDescription}>
            금전 피해, 즉시 위험, 금융 상담, 스미싱·기기 보안 등 필요한 도움에 따라 연락처가 달라요.
          </p>
        </div>
        <div className={styles.contactGrid}>
          <a href="tel:182"><strong>182</strong><span>경찰민원 안내·상담</span></a>
          <a href="tel:1394"><strong>1394</strong><span>전기통신금융사기 통합 신고·상담</span></a>
          <a href="tel:112"><strong>112</strong><span>긴급 경찰 신고</span></a>
          <a href="tel:1332"><strong>1332</strong><span>금융감독원 금융상담</span></a>
          <a href="tel:118"><strong>118</strong><span>KISA 스미싱·인터넷 보안 상담</span></a>
        </div>
      </section>
    </div>
  )
}
