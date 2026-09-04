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
  extractPhoneCandidates,
  type DamageReportInput,
  type RegistrationAnswers,
} from '../lib/registration-summary'
import { recommendEcrmCrimeType } from '../lib/ecrm-crime-type'
import { getEcrmContentQuestions } from '../lib/ecrm-content-questions'
import styles from './RegistrationPanel.module.css'

export const ECRM_URL = 'https://ecrm.police.go.kr/minwon/main'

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
  contentAnswers: {},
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
type TextInputKey = Exclude<keyof DamageReportInput, 'evidenceMaterials' | 'contentAnswers'>
type PhoneInputMode = 'ocr' | 'manual'
type DraftGenerationState = 'idle' | 'loading' | 'ai' | 'fallback' | 'error'
type NarrativeField = 'damageDetails' | 'incidentNarrative' | 'currentSituation'

const NARRATIVE_SECTION_FIELDS: Record<keyof GeneratedReportDraft['sections'], NarrativeField> = {
  damage_details: 'damageDetails',
  incident_narrative: 'incidentNarrative',
  current_situation: 'currentSituation',
}

function toReportDraftFacts(input: DamageReportInput): ReportDraftFacts {
  const contentDetails = Object.entries(input.contentAnswers ?? {})
    .filter(([, value]) => value.trim())
    .map(([label, value]) => `${label}: ${value}`)
    .join('\n')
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
    incident_narrative: [input.incidentNarrative, contentDetails].filter(Boolean).join('\n'),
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
  children,
}: {
  href: string
  children: string
}) {
  return (
    <a
      href={href}
      target="_blank"
      rel="noopener noreferrer"
      role="button"
      className={styles.externalLink}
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

function escapeXml(value: string): string {
  return value.replace(/[<>&'\"]/g, character => ({
    '<': '&lt;', '>': '&gt;', '&': '&amp;', "'": '&apos;', '"': '&quot;',
  })[character] ?? character)
}

async function createEcrmDraftDocx(text: string): Promise<Blob> {
  const { default: PizZip } = await import('pizzip')
  const zip = new PizZip()
  zip.file('[Content_Types].xml', '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
  zip.folder('_rels')?.file('.rels', '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
  const paragraphs = text.split('\n').map(line => `<w:p><w:r><w:rPr><w:rFonts w:eastAsia="Malgun Gothic"/></w:rPr><w:t xml:space="preserve">${escapeXml(line)}</w:t></w:r></w:p>`).join('')
  zip.folder('word')?.file('document.xml', `<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>${paragraphs}<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440"/></w:sectPr></w:body></w:document>`)
  return zip.generate({ type: 'blob', mimeType: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document' })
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
  const [phoneInputMode, setPhoneInputMode] = useState<PhoneInputMode>('ocr')
  const [copyState, setCopyState] = useState<OperationState>('idle')
  const [downloadState, setDownloadState] = useState<OperationState>('idle')
  const [editableDraft, setEditableDraft] = useState('')
  const initialDraftRequestedRef = useRef(false)
  const draftRequestIdRef = useRef(0)
  const lastGeneratedDraftRef = useRef('')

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
  const crimeTypeRecommendation = useMemo(
    () => recommendEcrmCrimeType([
      channels.join(' '),
      JSON.stringify(answers),
      Object.values(answerNotes).join(' '),
      Object.values(additionalInfo).join(' '),
      reportInput.serviceOrPlace,
      reportInput.damageDetails,
      reportInput.incidentNarrative,
      analysis?.display_ocr_text ?? '',
    ].join(' ')),
    [channels, answers, answerNotes, additionalInfo, reportInput.serviceOrPlace, reportInput.damageDetails, reportInput.incidentNarrative, analysis?.display_ocr_text],
  )
  const contentQuestions = useMemo(
    () => getEcrmContentQuestions(crimeTypeRecommendation.detailType),
    [crimeTypeRecommendation.detailType],
  )

  const resetDraftConfirmation = () => {
    setCopyState('idle')
    setDownloadState('idle')
  }

  useEffect(() => {
    setEditableDraft(current => {
      if (!current || current === lastGeneratedDraftRef.current) {
        lastGeneratedDraftRef.current = reportDraft.text
        return reportDraft.text
      }
      return current
    })
  }, [reportDraft.text])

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

  const updateContentAnswer = (id: string, value: string) => {
    setReportInput(current => ({
      ...current,
      contentAnswers: { ...(current.contentAnswers ?? {}), [id]: value },
    }))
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

  const copyDraft = async () => {
    setCopyState('idle')
    try {
      if (!navigator.clipboard?.writeText) throw new Error('Clipboard API unavailable')
      await navigator.clipboard.writeText(editableDraft)
      setCopyState('success')
    } catch {
      setCopyState('error')
    }
  }

  const downloadWordDraft = async () => {
    setDownloadState('idle')
    try {
      const documentBlob = await createEcrmDraftDocx(editableDraft)
      triggerDownload(documentBlob, `금융SOS_ECRM_피해진술초안_${localDateStamp(new Date())}.docx`)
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

      <section className={styles.section} aria-labelledby="crime-type-title">
        <div className={styles.sectionHeading}>
          <div>
            <p className={styles.stepLabel}>1. 범죄유형 선택</p>
            <h3 id="crime-type-title">ECRM 범죄유형을 확인하세요</h3>
          </div>
        </div>
        <div className={styles.crimeTypeRecommendation}>
          <span>추천 범죄유형</span>
          {crimeTypeRecommendation.detailType ? (
            <>
              <strong>{crimeTypeRecommendation.category} → {crimeTypeRecommendation.crimeType} → {crimeTypeRecommendation.detailType}</strong>
              <p>{crimeTypeRecommendation.reason} ECRM에서 최종 유형을 다시 확인해주세요.</p>
            </>
          ) : (
            <>
              <strong>유형을 확정하기 어려워요</strong>
              <p>{crimeTypeRecommendation.reason}</p>
            </>
          )}
        </div>
      </section>

      <section className={styles.section} aria-labelledby="preparation-title">
        <div className={styles.sectionHeading}>
          <div>
            <p className={styles.stepLabel}>2. 증거자료 첨부</p>
            <h3 id="preparation-title">ECRM에 준비할 자료</h3>
          </div>
        </div>
        <p className={styles.helperText}>실제로 보유한 자료만 준비하면 됩니다.</p>
        <ul className={styles.preparationMaterials}>
          <li>본인 신분증</li>
          <li>이체·결제 내역</li>
          <li>문자·메신저 등 대화 내역</li>
          <li>거래 게시물·상세 URL</li>
          <li>상대방 계좌·닉네임·전화번호</li>
          <li>그 밖에 피해를 확인할 수 있는 증거</li>
        </ul>
        <details className={styles.uploadRules}>
          <summary>ECRM 첨부 조건 보기</summary>
          <ul>
            <li>사용 가능한 신분증: 주민등록증, 운전면허증, 외국인등록증, 여권, 주민등록등본</li>
            <li>신분증과 증거자료는 각각 1MB 이하의 PNG·JPG·JPEG·BMP 이미지로 준비합니다.</li>
            <li>증거자료는 최대 70개이며, 이미지 크기는 3000×3000 이하·너비 200px 이상이어야 합니다.</li>
            <li>증거자료는 올린 순서대로 진술서에 첨부되므로 시간순으로 파일명을 정리해두세요.</li>
          </ul>
        </details>

      </section>

      <section className={styles.section} aria-labelledby="identity-title">
        <div className={styles.sectionHeading}>
          <div>
            <p className={styles.stepLabel}>3. 인적사항</p>
            <h3 id="identity-title">신고자 인적사항은 ECRM에서 입력하세요</h3>
          </div>
        </div>
        <p className={styles.helperText}>
          신고자 이름·인증방법·생년월일·주소·연락처는 본인인증 후 ECRM에서 직접 입력합니다. 금융 SOS에서는 개인정보를 다시 받지 않습니다.
        </p>
        <div className={styles.identityPreparation}>
          <h4>상대방 정보도 준비하세요</h4>
          <p>확인한 정보만 준비하면 됩니다. 모르는 항목은 ECRM에서 ‘모름’으로 입력할 수 있어요.</p>
          <ul>
            <li>상대방 이름 또는 업체명</li>
            <li>사이트·SNS 이름과 상대방 아이디·닉네임</li>
            <li>대표 URL·상세 URL</li>
            <li>전화번호</li>
            <li>계좌번호·은행명</li>
            <li>이메일·주소 등 추가로 확인한 정보</li>
          </ul>
          <small>사이트·SNS 정보 중 하나와 아이디·닉네임 또는 상세 URL이 있으면 ECRM 입력에 도움이 됩니다.</small>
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
            <p className={styles.stepLabel}>4. 내용 입력</p>
            <h3 id="facts-title">ECRM에 입력할 피해 사실을 정리하세요</h3>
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
          {contentQuestions.length > 0 && (
            <div className={`${styles.contentQuestions} ${styles.fullWidth}`}>
              <h4>이 유형에 필요한 내용만 확인할게요</h4>
              <p>알고 있는 사실만 작성하세요. 모르는 내용은 비워두어도 됩니다.</p>
              {contentQuestions.map(question => (
                <label key={question.id}>
                  <span>{question.label}</span>
                  <textarea
                    rows={2}
                    value={reportInput.contentAnswers?.[question.id] ?? ''}
                    onChange={event => updateContentAnswer(question.id, event.target.value)}
                    placeholder={question.placeholder}
                  />
                </label>
              ))}
            </div>
          )}
          <label className={styles.fullWidth}>
            <span>사이트·SNS·거래 장소·상세 URL</span>
            <input
              type="text"
              autoComplete="off"
              value={reportInput.serviceOrPlace}
              onChange={event => updateReportInput('serviceOrPlace', event.target.value)}
              placeholder="예: 중고거래 앱 이름과 게시물 상세 URL"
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

      </section>

      <section className={styles.section} aria-labelledby="draft-title">
        <div className={styles.sectionHeading}>
          <div>
            <p className={styles.stepLabel}>3. ECRM 피해 진술 초안</p>
            <h3 id="draft-title">육하원칙에 맞춘 내용을 확인하고 수정하세요</h3>
          </div>
        </div>
        <p className={styles.helperText}>
          상대방 정보와 피해 일시·장소·내용·과정을 정리했어요. 사실과 다른 부분은 직접 고쳐주세요.
        </p>
        {reportDraft.missingFields.length > 0 && (
          <p className={styles.missingFields}>확인이 필요한 항목: {reportDraft.missingFields.join(', ')}</p>
        )}
        <textarea
          className={styles.draftTextarea}
          aria-label="ECRM 피해 진술 초안"
          value={editableDraft}
          onChange={event => setEditableDraft(event.target.value)}
          rows={18}
        />
        <div className={styles.downloadActions}>
          <button type="button" className={styles.secondaryButton} onClick={copyDraft}>초안 복사</button>
          <button type="button" className={styles.primaryButton} onClick={() => void downloadWordDraft()}>Word로 저장</button>
        </div>
        <p className={styles.operationStatus} role="status" aria-live="polite">
          {copyState === 'success' && '초안을 클립보드에 복사했습니다.'}
          {copyState === 'error' && '복사하지 못했습니다. 브라우저 권한을 확인한 뒤 다시 시도해주세요.'}
          {downloadState === 'success' && '수정 가능한 Word 파일(.docx)로 저장했습니다.'}
          {downloadState === 'error' && 'Word 파일을 만들지 못했습니다. 다시 시도해주세요.'}
        </p>
      </section>

      <section className={styles.section} aria-labelledby="official-sites-title">
        <div className={styles.sectionHeading}>
          <div>
            <p className={styles.stepLabel}>4. 경찰청 공식 사이트에서 신고</p>
            <h3 id="official-sites-title">준비한 내용을 ECRM에 입력하세요</h3>
          </div>
        </div>
        <p className={styles.ecrmFlow}>유형 선택 → 증거 첨부 → 인적사항 → 내용 입력 → 완료</p>
        <p className={styles.helperText}>온라인 접수 후에는 원칙적으로 경찰서에 직접 방문해 임시 접수번호를 알리고 진술해야 합니다.</p>
        <ExternalRegistrationLink href={ECRM_URL}>경찰청 ECRM 신고 화면 열기</ExternalRegistrationLink>
      </section>
    </div>
  )
}
