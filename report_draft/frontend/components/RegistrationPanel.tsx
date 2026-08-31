'use client'

import { useMemo, useState } from 'react'

import type { AnalysisResult } from '../lib/api'
import {
  countMaskedSensitiveData,
  createDamageReportDraft,
  createRegistrationSummary,
  EVIDENCE_OPTIONS,
  type DamageReportInput,
  type RegistrationAnswers,
} from '../lib/registration-summary'
import styles from './RegistrationPanel.module.css'

// The official public page currently routes registration through TheCheat's own
// app verification flow. Its documented API is a partner-only lookup API, not a
// public damage-registration API, so this client never sends user data to it.
export const THECHEAT_REGISTRATION_URL = 'https://thecheat.co.kr/rb/?mod=_fraud_registration_notice'
export const ECRM_URL = 'https://ecrm.police.go.kr/minwon/main'

const EMPTY_REPORT_INPUT: DamageReportInput = {
  phone: '',
  account: '',
  bank: '',
  amount: '',
  occurredAt: '',
  serviceOrPlace: '',
  counterpartyIdentity: '',
  incidentNarrative: '',
  currentSituation: '',
  evidenceMaterials: [],
}

interface RegistrationPanelProps {
  answers: RegistrationAnswers
  analysis: AnalysisResult | null
}

type OperationState = 'idle' | 'success' | 'error'
type TextInputKey = Exclude<keyof DamageReportInput, 'evidenceMaterials'>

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

export default function RegistrationPanel({ answers, analysis }: RegistrationPanelProps) {
  const [reportInput, setReportInput] = useState<DamageReportInput>(EMPTY_REPORT_INPUT)
  const [counterpartyConfirmed, setCounterpartyConfirmed] = useState(false)
  const [reviewConfirmed, setReviewConfirmed] = useState(false)
  const [copyState, setCopyState] = useState<OperationState>('idle')
  const [downloadState, setDownloadState] = useState<OperationState>('idle')
  const [previewOpen, setPreviewOpen] = useState(false)
  const [previewConfirmed, setPreviewConfirmed] = useState(false)

  const preparation = useMemo(() => createRegistrationSummary(answers), [answers])
  const sensitiveDetections = useMemo(
    () => countMaskedSensitiveData(analysis?.ocr_text),
    [analysis?.ocr_text],
  )
  const reportDraft = useMemo(
    () => createDamageReportDraft(answers, reportInput),
    [answers, reportInput],
  )
  const externalLinksEnabled = counterpartyConfirmed && reviewConfirmed

  const resetDraftConfirmation = () => {
    setPreviewConfirmed(false)
    setCopyState('idle')
    setDownloadState('idle')
  }

  const updateReportInput = (key: TextInputKey, value: string) => {
    setReportInput(current => ({ ...current, [key]: value }))
    resetDraftConfirmation()
  }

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
    if (!previewOpen || !previewConfirmed) return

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

  const focusReportField = (targetId: string) => {
    setPreviewOpen(false)
    setPreviewConfirmed(false)
    const target = document.getElementById(targetId)
    target?.scrollIntoView({ behavior: 'smooth', block: 'center' })
    window.setTimeout(() => target?.focus({ preventScroll: true }), 0)
  }

  const downloadDraft = () => {
    if (!previewOpen || !previewConfirmed) return

    setDownloadState('idle')
    try {
      const blob = new Blob([`\uFEFF${reportDraft.text}`], { type: 'text/plain;charset=utf-8' })
      const objectUrl = URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = objectUrl
      link.download = `금융SOS_피해신고_내용초안_${localDateStamp(new Date())}.txt`
      document.body.appendChild(link)
      link.click()
      link.remove()
      window.setTimeout(() => URL.revokeObjectURL(objectUrl), 0)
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
          이 기능은 더치트나 경찰에 자동으로 접수하지 않습니다. 아래 내용을 확인한 뒤 공식 사이트에서 피해자가 직접 등록·신고해야 합니다.
        </p>
      </section>

      <section className={styles.section} aria-labelledby="preparation-title">
        <div className={styles.sectionHeading}>
          <div>
            <p className={styles.stepLabel}>1. 신고 전 준비할 자료</p>
            <h3 id="preparation-title">증거자료 준비 체크리스트</h3>
          </div>
        </div>
        <p className={styles.helperText}>
          아래 목록은 준비 안내이며 신고 내용 초안에 자동으로 포함되지 않습니다. 실제 보유한 자료는 다음 입력 영역에서 직접 선택해주세요.
        </p>
        <ul className={styles.preparationChecklist}>
          {preparation.evidenceChecklist.map(item => <li key={item}>{item}</li>)}
        </ul>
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
            감지 개수만 표시하며 가려지기 전 번호는 복원하지 않습니다. OCR에서 발견한 값을 상대방 정보로 자동 지정하지도 않습니다.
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
          아래 값은 OCR에서 자동 등록된 정보가 아니라 사용자가 직접 확인한 정보입니다. 서버로 전송하거나 브라우저 저장소에 보관하지 않으며, 홈으로 돌아가거나 처음부터 다시 시작하면 삭제됩니다.
        </p>

        <div className={styles.formGrid}>
          <label className={styles.fullWidth}>
            <span>거래·연락이 이루어진 서비스 또는 장소</span>
            <input
              id="report-service-or-place"
              type="text"
              autoComplete="off"
              value={reportInput.serviceOrPlace}
              onChange={event => updateReportInput('serviceOrPlace', event.target.value)}
              placeholder="예: 중고거래 앱, 메신저, 전화, OO은행 앱"
            />
          </label>
          <label className={styles.fullWidth}>
            <span>상대방 이름·닉네임·아이디</span>
            <input
              id="report-counterparty-identity"
              type="text"
              autoComplete="off"
              value={reportInput.counterpartyIdentity}
              onChange={event => updateReportInput('counterpartyIdentity', event.target.value)}
              placeholder="직접 확인한 이름·닉네임·아이디"
            />
          </label>
          <label>
            <span>상대방 전화번호</span>
            <input
              id="report-phone"
              type="tel"
              inputMode="tel"
              autoComplete="off"
              value={reportInput.phone}
              onChange={event => updateReportInput('phone', event.target.value)}
              placeholder="직접 확인한 경우에만 입력"
            />
          </label>
          <label>
            <span>상대방 계좌번호</span>
            <input
              id="report-account"
              type="text"
              inputMode="numeric"
              autoComplete="off"
              value={reportInput.account}
              onChange={event => updateReportInput('account', event.target.value)}
              placeholder="직접 확인한 경우에만 입력"
            />
          </label>
          <label>
            <span>은행명 <em>선택</em></span>
            <input
              id="report-bank"
              type="text"
              autoComplete="off"
              value={reportInput.bank}
              onChange={event => updateReportInput('bank', event.target.value)}
              placeholder="예: OO은행"
            />
          </label>
          <label>
            <span>피해금액</span>
            <input
              id="report-amount"
              type="text"
              inputMode="numeric"
              autoComplete="off"
              value={reportInput.amount}
              onChange={event => updateReportInput('amount', event.target.value)}
              placeholder="예: 500,000원"
            />
          </label>
          <label className={styles.fullWidth}>
            <span>피해 일시</span>
            <input
              id="report-occurred-at"
              type="datetime-local"
              value={reportInput.occurredAt}
              onChange={event => updateReportInput('occurredAt', event.target.value)}
            />
          </label>
          <label className={styles.fullWidth}>
            <span>피해 발생·진행 경위</span>
            <textarea
              id="report-incident-narrative"
              rows={6}
              value={reportInput.incidentNarrative}
              onChange={event => updateReportInput('incidentNarrative', event.target.value)}
              placeholder="상대방이 어떻게 접근했고 어떤 대화와 행동이 이어졌는지 시간순으로 직접 작성해주세요."
            />
          </label>
          <label className={styles.fullWidth}>
            <span>피해 후 현재 상황</span>
            <textarea
              id="report-current-situation"
              rows={4}
              value={reportInput.currentSituation}
              onChange={event => updateReportInput('currentSituation', event.target.value)}
              placeholder="추가 연락, 연락 두절, 미배송, 계정·기기 이상 등 현재 확인한 상황을 작성해주세요."
            />
          </label>
        </div>

        <fieldset id="report-evidence-materials" className={styles.evidenceChoices} tabIndex={-1}>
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
            <p className={styles.stepLabel}>3. 상담용 신고 초안 검토</p>
            <h3 id="draft-title">상담자가 한눈에 이해할 수 있게 정리했어요</h3>
          </div>
          <button type="button" className={styles.secondaryButton} onClick={openPreview}>
            1페이지 초안 검토하기
          </button>
        </div>
        <p className={styles.helperText}>
          분석 위험도나 위험 신호는 포함하지 않습니다. 사용자가 직접 입력하거나 선택한 사실만 정리하며 원본 이미지와 OCR 원문도 넣지 않습니다.
        </p>

        <div className={styles.completionCard}>
          <div className={styles.completionHeading}>
            <div>
              <span>핵심 항목 작성도</span>
              <strong>{reportDraft.completion.completed}/{reportDraft.completion.total}개</strong>
            </div>
            <span>
              {reportDraft.missingFieldTargets.length > 0
                ? `${reportDraft.missingFieldTargets.length}개 항목을 더 확인해주세요.`
                : '핵심 항목을 모두 작성했습니다.'}
            </span>
          </div>
          <div
            className={styles.completionTrack}
            role="progressbar"
            aria-label="신고 초안 핵심 항목 작성도"
            aria-valuemin={0}
            aria-valuemax={reportDraft.completion.total}
            aria-valuenow={reportDraft.completion.completed}
          >
            <span
              style={{
                width: `${(reportDraft.completion.completed / reportDraft.completion.total) * 100}%`,
              }}
            />
          </div>

          {reportDraft.missingFieldTargets.length > 0 && (
            <div className={styles.missingFields}>
              <strong>확인이 필요한 항목</strong>
              <div>
                {reportDraft.missingFieldTargets.map(field => (
                  <button
                    key={field.targetId}
                    type="button"
                    onClick={() => focusReportField(field.targetId)}
                  >
                    {field.label} 수정
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>

        {previewOpen && (
          <div className={styles.preview}>
            <div className={styles.previewHeading}>
              <div>
                <span>상담 전달용 1페이지 요약</span>
                <h4>사이버사기 피해 사실관계 초안</h4>
              </div>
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
                이 문서는 상담과 신고를 준비하기 위한 초안입니다. 사실과 다른 내용이 없는지 확인하고 [직접 작성 필요] 부분을 보완해주세요. 파일 생성만으로 신고가 접수되지는 않습니다.
              </p>
              {reportDraft.missingFields.length > 0 ? (
                <p><strong>확인이 필요한 핵심 항목:</strong> {reportDraft.missingFields.join(', ')}</p>
              ) : (
                <p>핵심 입력 항목이 모두 작성되었습니다. 각 섹션의 사실관계를 한 번 더 확인해주세요.</p>
              )}
            </div>

            <div className={styles.reviewSections}>
              {reportDraft.reviewSections.map(section => (
                <article key={section.id} className={styles.reviewSection}>
                  <h5>{section.title}</h5>
                  <dl>
                    {section.items.map(item => (
                      <div key={`${section.id}-${item.label}`} className={styles.reviewItem}>
                        <div>
                          <dt>{item.label}</dt>
                          <dd className={item.value.includes('[직접 작성 필요]') ? styles.requiredValue : undefined}>
                            {item.value}
                          </dd>
                        </div>
                        {item.targetId && (
                          <button type="button" onClick={() => focusReportField(item.targetId!)}>
                            수정하기
                          </button>
                        )}
                      </div>
                    ))}
                  </dl>
                </article>
              ))}
            </div>

            <label className={styles.includeOption}>
              <input
                type="checkbox"
                checked={previewConfirmed}
                onChange={event => {
                  setPreviewConfirmed(event.target.checked)
                  setCopyState('idle')
                  setDownloadState('idle')
                }}
              />
              <span>각 섹션의 사실관계와 확인이 필요한 항목을 검토했습니다.</span>
            </label>
            <div className={styles.draftActions}>
              <button
                type="button"
                className={styles.secondaryButton}
                disabled={!previewConfirmed}
                onClick={copyDraft}
              >
                상담용 초안 복사
              </button>
              <button
                type="button"
                className={styles.primaryButton}
                disabled={!previewConfirmed}
                onClick={downloadDraft}
              >
                피해 신고 내용 초안 다운로드
              </button>
            </div>
          </div>
        )}

        <p className={styles.operationStatus} role="status" aria-live="polite">
          {copyState === 'success' && '상담용 피해 신고 초안을 클립보드에 복사했습니다.'}
          {copyState === 'error' && '복사하지 못했습니다. 브라우저 권한을 확인한 뒤 다시 시도해주세요.'}
          {downloadState === 'success' && '피해 신고 내용 초안 파일을 생성했습니다.'}
          {downloadState === 'error' && '파일을 만들지 못했습니다. 브라우저 다운로드 설정을 확인한 뒤 다시 시도해주세요.'}
        </p>
      </section>

      <section className={styles.section} aria-labelledby="official-sites-title">
        <div className={styles.sectionHeading}>
          <div>
            <p className={styles.stepLabel}>4. 공식 사이트에서 직접 등록</p>
            <h3 id="official-sites-title">입력 내용을 다시 확인해주세요</h3>
          </div>
        </div>

        <div className={styles.serviceGrid}>
          <article className={styles.serviceCard}>
            <span className={styles.serviceBadge}>피해사례 공유</span>
            <h4>더치트 피해사례 등록 안내</h4>
            <p>
              더치트 공식 등록 안내에서 앱 설치·로그인·피해사실 검증 절차를 직접 진행합니다. 이 화면의 입력값은 더치트로 자동 전송되지 않습니다.
            </p>
            <ExternalRegistrationLink href={THECHEAT_REGISTRATION_URL} disabled={!externalLinksEnabled}>
              더치트 공식 등록 안내 열기
            </ExternalRegistrationLink>
          </article>

          <article className={styles.serviceCard}>
            <span className={styles.serviceBadge}>경찰 신고</span>
            <h4>경찰 ECRM 신고 안내</h4>
            <ul>
              <li>신고는 실제 피해자가 직접 진행해야 합니다.</li>
              <li>신분증·이체내역서·메신저 대화·통화내역 등이 필요할 수 있습니다.</li>
              <li>온라인 신고 뒤 경찰서 방문이나 추가 진술이 요구될 수 있습니다.</li>
              <li>금융 SOS는 신고를 대신 접수하지 않습니다.</li>
            </ul>
            <ExternalRegistrationLink href={ECRM_URL} disabled={!externalLinksEnabled}>
              경찰 ECRM에서 직접 신고
            </ExternalRegistrationLink>
          </article>
        </div>

        <fieldset className={styles.confirmations}>
          <legend>외부 사이트로 이동하기 전 확인</legend>
          <label>
            <input
              type="checkbox"
              checked={counterpartyConfirmed}
              onChange={event => setCounterpartyConfirmed(event.target.checked)}
            />
            <span>입력한 전화번호와 계좌번호가 피해자 본인이 아닌 상대방 정보임을 확인했습니다.</span>
          </label>
          <label>
            <input
              type="checkbox"
              checked={reviewConfirmed}
              onChange={event => setReviewConfirmed(event.target.checked)}
            />
            <span>외부 서비스에 입력하기 전 내용을 다시 확인하겠습니다.</span>
          </label>
          <p aria-live="polite">
            {externalLinksEnabled
              ? '확인이 완료되었습니다. 공식 사이트에서 내용을 다시 검토하고 직접 등록·신고해주세요.'
              : '두 항목을 모두 확인하면 공식 사이트 이동 버튼이 활성화됩니다.'}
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
          <a href="tel:1394"><strong>1394</strong><span>전기통신금융사기 통합 신고·상담</span></a>
          <a href="tel:112"><strong>112</strong><span>긴급 경찰 신고</span></a>
          <a href="tel:1332"><strong>1332</strong><span>금융감독원 금융상담</span></a>
          <a href="tel:118"><strong>118</strong><span>KISA 스미싱·인터넷 보안 상담</span></a>
        </div>
      </section>

    </div>
  )
}
