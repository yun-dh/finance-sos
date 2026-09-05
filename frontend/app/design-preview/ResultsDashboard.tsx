'use client'

import { useEffect, useState, type ReactNode } from 'react'
import { HIDDEN_REGISTRATION_ROUTE_IDS, requestReportDraft, type AnalysisAnswer, type AnalysisResult, type ReportDraftFacts, type RouteDraft, type RouteId, type SituationType } from '../../lib/api'
import { groupActionsByPriority } from '../../lib/action-plan'
import { createEcrmDraftImages, ECRM_IMAGE_MAX_BYTES, localDateStamp, triggerDownload } from '../../lib/ecrm-draft-files'
import { getReportPreparationOptions, recommendEcrmReportCrimeType, recommendPrimaryRouteId, recommendReportPreparationType } from '../../lib/report-preparation'
import styles from './design-preview.module.css'

type Tab = 'summary' | 'report'

interface ResultsDashboardProps {
  analysis: AnalysisResult
  situation: SituationType
  channels: string[]
  answers: Record<string, AnalysisAnswer>
  answerNotes: Record<string, string>
  additionalInfo: Record<string, string>
  onOpenReportDraft: (routeId?: RouteId) => void
  externalLookupContent: ReactNode
}

const riskLabels: Record<AnalysisResult['risk_level'], string> = {
  urgent: '긴급',
  caution: '주의',
  unclear: '판단 어려움',
}

const routeLabels: Record<string, string> = {
  ECRM: '경찰청 ECRM',
  KISA_PRIVACY: 'KISA 개인정보 침해·유출',
  KISA_SECURITY: 'KISA 침해사고 신고',
  KISA_CALLER_ID_SPOOFING: 'KISA 발신번호 거짓표시',
  KISA_SPAM: 'KISA 불법스팸',
  VOICE_PHISHING_1394: '보이스피싱 통합신고대응센터 1394',
  FINANCIAL_PAYMENT_STOP: '거래 금융회사 지급정지',
}

function ReportPreparationCard({
  routeId,
  routeLabel,
  officialUrl,
  analysis,
  answers,
  channels,
  additionalInfo,
  summaryText,
}: {
  routeId: RouteId
  routeLabel: string
  officialUrl?: string | null
  analysis: AnalysisResult
  answers: Record<string, AnalysisAnswer>
  channels: string[]
  additionalInfo: Record<string, string>
  summaryText: string
}) {
  const options = getReportPreparationOptions(routeId)
  const recommendedType = recommendReportPreparationType(routeId, analysis, answers, channels, additionalInfo)
  const [selectedTypeId, setSelectedTypeId] = useState(recommendedType.id)
  const [checkedQuestions, setCheckedQuestions] = useState<Set<string>>(new Set())
  const [copyState, setCopyState] = useState<'idle' | 'success' | 'error'>('idle')
  const guide = options.find(option => option.id === selectedTypeId) ?? recommendedType
  const isEcrm = routeId === 'ECRM'
  const typeHeading = isEcrm ? '추천 ECRM 범죄유형을 확인하세요' : `추천 ${routeLabel} 신고 유형을 확인하세요`
  const typeLabel = isEcrm ? '범죄유형' : '신고 유형'
  const recommendationLabel = analysis.routing_analysis?.analysis_mode === 'ai' ? 'AI·규칙 추천' : '입력 기반 추천'
  const ecrmCrimeRecommendation = isEcrm ? recommendEcrmReportCrimeType(analysis, answers, channels, additionalInfo) : null
  const ecrmCandidates = ecrmCrimeRecommendation?.matchedDetailTypes ?? []

  useEffect(() => {
    setSelectedTypeId(recommendedType.id)
    setCheckedQuestions(new Set())
    setCopyState('idle')
  }, [routeId, recommendedType.id])

  const toggleQuestion = (question: string) => {
    setCheckedQuestions(current => {
      const next = new Set(current)
      if (next.has(question)) next.delete(question)
      else next.add(question)
      return next
    })
  }

  const copySummary = async () => {
    try {
      if (!navigator.clipboard?.writeText) throw new Error('Clipboard unavailable')
      await navigator.clipboard.writeText([`${routeLabel} ${typeLabel}: ${guide.label}`, '', summaryText].filter(Boolean).join('\n'))
      setCopyState('success')
    } catch {
      setCopyState('error')
    }
  }

  return (
    <section className={styles.reportPrepCard} aria-labelledby="report-preparation-title">
      <div className={styles.reportPrepHeader}>
        <div><span className={styles.stepLabel}>1. {typeLabel} 최종 확인</span><h4 id="report-preparation-title">{typeHeading}</h4><p>입력한 내용 기준 추천이에요. 공식 신고 화면에서 최종 분류를 한 번 더 확인해주세요.</p></div>
        <span className={styles.aiBadge}>{recommendationLabel}</span>
      </div>
      <div className={styles.reportPrepOptions} role="radiogroup" aria-label={`${routeLabel} ${typeLabel} 선택`}>
        {options.map(option => <button key={option.id} type="button" role="radio" aria-checked={selectedTypeId === option.id} className={selectedTypeId === option.id ? styles.reportPrepOptionActive : styles.reportPrepOption} onClick={() => { setSelectedTypeId(option.id); setCheckedQuestions(new Set()); setCopyState('idle') }}>{option.label}</button>)}
      </div>
      <p className={styles.reportPrepRecommendation}><strong>현재 선택: {guide.label}</strong> · {guide.description}</p>
      {isEcrm && ecrmCandidates.length > 0 && <div className={styles.ecrmTypeHint} aria-live="polite"><div><span>공식 ECRM 세부유형 후보</span><strong>{ecrmCandidates.slice(0, 3).join(' · ')}{ecrmCandidates.length > 3 ? ` 외 ${ecrmCandidates.length - 3}개` : ''}</strong></div><p>{ecrmCrimeRecommendation?.reason}</p></div>}
      <div className={styles.reportPrepQuestionBlock}>
        <div className={styles.reportPrepBlockHeading}><div><span className={styles.stepLabel}>2. 신고 전 사실 확인</span><h4>이 유형에서 확인할 핵심 질문</h4></div><span>{checkedQuestions.size} / {guide.questions.length} 확인</span></div>
        <div className={styles.reportPrepQuestionList}>{guide.questions.map(question => <label key={question} className={checkedQuestions.has(question) ? styles.reportPrepQuestionChecked : ''}><input type="checkbox" checked={checkedQuestions.has(question)} onChange={() => toggleQuestion(question)} /><span>{question}</span></label>)}</div>
      </div>
      <div className={styles.reportPrepMaterialColumns}>
        <div><h4>3. 이 유형에서 꼭 준비할 자료</h4><ul>{guide.required.map(item => <li key={item}>{item}</li>)}</ul></div>
        <div><h4>있으면 좋은 자료</h4><ul>{guide.recommended.map(item => <li key={item}>{item}</li>)}</ul></div>
      </div>
      {routeId.startsWith('KISA_') && <p className={styles.kisaEvidenceNote}>증거자료는 이 화면에서 전송하지 않아요. 사진·녹음 등 원본 파일은 공식 KISA 신고 화면에서 직접 첨부해주세요.</p>}
      <div className={styles.reportPrepActions}><button type="button" className={styles.copyButton} onClick={() => void copySummary()}>상황 요약 복사</button>{officialUrl && <a className={styles.primaryButton} href={officialUrl} target="_blank" rel="noreferrer">공식 신고 화면 열기 ↗</a>}</div>
      <p role="status" aria-live="polite" className={styles.copyStatus}>{copyState === 'success' && '선택한 유형과 상황 요약을 복사했습니다.'}{copyState === 'error' && '복사하지 못했어요. 초안 내용을 직접 선택해 복사해주세요.'}</p>
      <p className={styles.reportPrepNote}>유형은 신고를 돕기 위한 추천입니다. 최종 분류와 입력 항목은 공식 신고 화면의 안내를 따라주세요.</p>
    </section>
  )
}

function draftLabel(draft: RouteDraft): string {
  return routeLabels[draft.route_id] ?? draft.title
}

function riskClass(level: AnalysisResult['risk_level']): string {
  return level === 'urgent' ? styles.urgentNumber : level === 'caution' ? styles.cautionNumber : styles.unclearNumber
}

function createEditableCopyText(draft: RouteDraft, fields: Record<string, string>): string {
  return [
    draft.title,
    '',
    ...Object.entries(fields).flatMap(([label, value]) => [`${label}: ${value || '입력되지 않음'}`]),
    ...(draft.missing_fields.length > 0 ? ['', `추가 확인 필요: ${draft.missing_fields.join(' · ')}`] : []),
  ].join('\n')
}

function firstField(fields: Record<string, string>, labels: string[]): string {
  const label = labels.find(candidate => fields[candidate] !== undefined)
  return label ? fields[label] : ''
}

function toReportDraftFacts(fields: Record<string, string>): ReportDraftFacts {
  return {
    phone: firstField(fields, ['발신번호', '상대방 전화번호']),
    email: firstField(fields, ['상대방 이메일', '이메일']),
    account: firstField(fields, ['상대방 계좌번호', '계좌번호']),
    bank: firstField(fields, ['은행명', '금융회사']),
    amount: firstField(fields, ['피해 금액', '피해금액', '금액']),
    occurred_at: firstField(fields, ['피해 일시', '발생 일시', '수신 일시']),
    service_or_place: firstField(fields, ['피해 장소·경로', '거래·연락이 이루어진 서비스 또는 장소', 'URL']),
    counterparty_identity: firstField(fields, ['상대방 정보', '유출 주체·상대방', '상대방 이름·닉네임·아이디', '발신자']),
    damage_details: firstField(fields, ['피해 내역', '침해·유출 내용', '신고 내용', '스팸 내용']),
    incident_narrative: firstField(fields, ['범죄 피해 과정', '피해 발생·진행 경위', '통화·문자 내용']),
    current_situation: firstField(fields, ['피해 후 현재 상황', '현재 조치', '현재 상태']),
    evidence_materials: firstField(fields, ['증거자료']).split(' · ').filter(Boolean),
  }
}

export default function ResultsDashboard({ analysis, situation, channels, answers, answerNotes, additionalInfo, onOpenReportDraft, externalLookupContent }: ResultsDashboardProps) {
  const drafts = (analysis.route_drafts ?? []).filter(draft => !HIDDEN_REGISTRATION_ROUTE_IDS.has(draft.route_id))
  const [tab, setTab] = useState<Tab>('summary')
  const [copyState, setCopyState] = useState<'idle' | 'success' | 'error'>('idle')
  const [aiState, setAiState] = useState<'idle' | 'loading' | 'success' | 'error'>('idle')
  const [ecrmDownloadState, setEcrmDownloadState] = useState<'idle' | 'loading' | 'success' | 'error'>('idle')
  const [ecrmDownloadPageCount, setEcrmDownloadPageCount] = useState(0)
  const [ecrmPreviewConfirmed, setEcrmPreviewConfirmed] = useState(false)
  const recommendedRouteId = recommendPrimaryRouteId(analysis, situation, answers, channels, additionalInfo, drafts)
  const recommendedDraft = drafts.find(draft => draft.route_id === recommendedRouteId) ?? drafts[0]
  const [activeDraftId, setActiveDraftId] = useState<RouteId | null>(recommendedDraft?.route_id ?? null)
  const [draftFieldsByRoute, setDraftFieldsByRoute] = useState<Record<string, Record<string, string>>>(() =>
    Object.fromEntries(drafts.map(draft => [draft.route_id, { ...draft.fields }])) as Record<string, Record<string, string>>,
  )
  const activeDraft = drafts.find(draft => draft.route_id === activeDraftId) ?? drafts[0]
  const activeDraftFields = activeDraft ? draftFieldsByRoute[activeDraft.route_id] ?? activeDraft.fields : {}
  const activeRoute = activeDraft ? analysis.routing_analysis?.routes.find(route => route.route_id === activeDraft.route_id) : undefined
  const activeDraftCopyText = activeDraft ? createEditableCopyText(activeDraft, activeDraftFields) : ''
  const signals = analysis.signals.slice(0, 4)
  const responseOrder = groupActionsByPriority(analysis.actions ?? [])
  const followUpActions = responseOrder.followUp.slice(0, 2)
  const checkActions = responseOrder.check.slice(0, 2)
  const hasResponseOrder = Boolean(responseOrder.primary || followUpActions.length > 0 || checkActions.length > 0)
  const similarCase = analysis.similar_cases[0]
  const level = analysis.risk_level

  useEffect(() => {
    const nextRecommendedRouteId = recommendPrimaryRouteId(analysis, situation, answers, channels, additionalInfo, drafts)
    setActiveDraftId(drafts.find(draft => draft.route_id === nextRecommendedRouteId)?.route_id ?? drafts[0]?.route_id ?? null)
    setDraftFieldsByRoute(Object.fromEntries(drafts.map(draft => [draft.route_id, { ...draft.fields }])) as Record<string, Record<string, string>>)
    setCopyState('idle')
    setAiState('idle')
    setEcrmDownloadState('idle')
    setEcrmDownloadPageCount(0)
    setEcrmPreviewConfirmed(false)
  }, [analysis])

  const updateDraftField = (label: string, value: string) => {
    if (!activeDraft) return
    setDraftFieldsByRoute(current => ({
      ...current,
      [activeDraft.route_id]: { ...current[activeDraft.route_id], [label]: value },
    }))
    setCopyState('idle')
    setAiState('idle')
  }


  const requestAiDraft = async () => {
    if (!activeDraft) return
    setAiState('loading')
    setCopyState('idle')
    const result = await requestReportDraft({
      situation,
      channels,
      answers,
      answerNotes,
      additionalInfo,
      facts: toReportDraftFacts(activeDraftFields),
    })
    if (!result) {
      setAiState('error')
      return
    }
    setDraftFieldsByRoute(current => {
      const nextFields = { ...(current[activeDraft.route_id] ?? activeDraft.fields) }
      const damageLabel = ['피해 내역', '침해·유출 내용', '신고 내용', '스팸 내용'].find(label => nextFields[label] !== undefined)
      const incidentLabel = ['범죄 피해 과정', '피해 발생·진행 경위', '통화·문자 내용'].find(label => nextFields[label] !== undefined)
      const situationLabel = ['피해 후 현재 상황', '현재 조치', '현재 상태'].find(label => nextFields[label] !== undefined)
      if (damageLabel && result.sections.damage_details.trim()) nextFields[damageLabel] = result.sections.damage_details.trim()
      if (incidentLabel && result.sections.incident_narrative.trim()) nextFields[incidentLabel] = result.sections.incident_narrative.trim()
      if (situationLabel && result.sections.current_situation.trim()) nextFields[situationLabel] = result.sections.current_situation.trim()
      return { ...current, [activeDraft.route_id]: nextFields }
    })
    setAiState('success')
  }

  const downloadEcrmDraft = async () => {
    if (!activeDraft || activeDraft.route_id !== 'ECRM' || !ecrmPreviewConfirmed) return
    setEcrmDownloadState('loading')
    setEcrmDownloadPageCount(0)
    try {
      const blobs = await createEcrmDraftImages(activeDraftCopyText)
      const dateStamp = localDateStamp(new Date())
      blobs.forEach((blob, pageIndex) => {
        const pageSuffix = blobs.length > 1 ? `_${pageIndex + 1}` : ''
        triggerDownload(blob, `금융SOS_ECRM_기타첨부_피해진술초안_${dateStamp}${pageSuffix}.jpg`)
      })
      setEcrmDownloadPageCount(blobs.length)
      setEcrmDownloadState('success')
    } catch {
      setEcrmDownloadState('error')
    }
  }

  const copyDraft = async (draft: RouteDraft) => {
    setCopyState('idle')
    try {
      if (!navigator.clipboard?.writeText) throw new Error('Clipboard unavailable')
      const fields = draftFieldsByRoute[draft.route_id] ?? draft.fields
      await navigator.clipboard.writeText(createEditableCopyText(draft, fields))
      setCopyState('success')
    } catch {
      setCopyState('error')
    }
  }

  return (
    <section className={styles.dashboard} aria-label="새 결과 화면 견본">
      <div className={styles.dashboardHeader}>
        <div>
          <p className={styles.eyebrow}>분석이 완료됐어요 · 입력 내용 기반</p>
          <h1>지금은 <strong>{level === 'urgent' ? '즉시 대응' : level === 'caution' ? '빠른 대응' : '차분한 확인'}</strong>이<br />가장 중요한 단계예요.</h1>
          <p className={styles.heroCopy}>{analysis.summary}<br />아래 내용을 차례로 확인해 보세요.</p>
        </div>
        <div className={`${styles.scoreCard} ${styles.dynamicScoreCard}`} aria-label={`위험도 ${riskLabels[level]}`}>
          <div className={`${styles.scoreRing} ${riskClass(level)}`}><span>{riskLabels[level]}</span><strong>!</strong><small>분석 결과</small></div>
          <div><p>현재 위험도</p><span>공식 자료와 입력 내용을 비교했어요</span></div>
        </div>
      </div>

      <nav className={styles.tabs} aria-label="새 결과 화면 보기">
        <button className={tab === 'summary' ? styles.activeTab : ''} onClick={() => setTab('summary')} type="button">한눈에 보기</button>
        <button className={tab === 'report' ? styles.activeTab : ''} onClick={() => setTab('report')} type="button">신고 도우미 <b>{drafts.length}</b></button>
      </nav>

      {tab === 'summary' && (
        <div className={styles.dashboardGrid}>
          <section className={`${styles.panel} ${styles.signalPanel}`}>
            <div className={styles.panelHeading}><div><span className={styles.sectionKicker}>01 · RESPONSE ORDER</span><h2>지금은 이 순서로 확인하세요</h2></div><span className={styles.signalCount}>{hasResponseOrder ? `${(responseOrder.primary ? 1 : 0) + followUpActions.length + checkActions.length}단계` : '확인 필요'}</span></div>
            {hasResponseOrder && <div className={styles.responseOrder} aria-label="위험 신호 확인 후 대응 순서">
              <p className={styles.responseOrderIntro}>위험 신호를 확인했다면 아래 순서대로 추가 피해를 막아주세요.</p>
              <ol className={styles.responseOrderList}>
                {responseOrder.primary && <li className={`${styles.responseOrderItem} ${styles.responseOrderPrimary}`}>
                  <span className={styles.responseOrderNumber}>01</span>
                  <div className={styles.responseOrderItemCopy}><span className={styles.responseOrderLabel}>가장 먼저</span><strong>{responseOrder.primary.title}</strong><p>{responseOrder.primary.description}</p></div>
                </li>}
                {followUpActions.map((action, index) => <li className={styles.responseOrderItem} key={`follow-up-${action.action_id}`}>
                  <span className={styles.responseOrderNumber}>{String((responseOrder.primary ? 2 : 1) + index).padStart(2, '0')}</span>
                  <div className={styles.responseOrderItemCopy}><span className={styles.responseOrderLabel}>바로 이어서</span><strong>{action.title}</strong><p>{action.description}</p></div>
                </li>)}
                {checkActions.map((action, index) => <li className={styles.responseOrderItem} key={`check-${action.action_id}`}>
                  <span className={styles.responseOrderNumber}>{String((responseOrder.primary ? 1 : 0) + followUpActions.length + index + 1).padStart(2, '0')}</span>
                  <div className={styles.responseOrderItemCopy}><span className={styles.responseOrderLabel}>확인·준비</span><strong>{action.title}</strong><p>{action.description}</p></div>
                </li>)}
              </ol>
            </div>}
            {!hasResponseOrder && <p className={styles.responseOrderEmpty}>현재 확인된 대응 항목이 없어요. 아래 위험 신호와 공식 사례를 함께 확인해주세요.</p>}
            <div className={styles.signalSection}>
              <div className={styles.signalSectionHeading}><div><span className={styles.sectionKicker}>02 · WHY THIS RESULT</span><h3>확인된 위험 신호</h3></div><span className={styles.signalCount}>{signals.length}개</span></div>
              <div className={styles.signalList} aria-label="확인된 위험 신호 목록">
                {signals.length > 0 ? signals.map((signal, index) => <article className={styles.signalItem} key={`${signal.title}-${index}`}>
                  <span className={`${styles.signalMarker} ${index < 2 ? styles.signalMarkerWarm : ''}`}>{String(index + 1).padStart(2, '0')}</span>
                  <div className={styles.signalItemBody}><strong>{signal.title}</strong>{signal.description && <p>{signal.description}</p>}</div>
                </article>) : <div className={styles.signalEmpty}>입력한 내용에서 추가로 확인된 위험 신호가 없어요.</div>}
              </div>
              <div className={styles.signalNote}><span className={styles.infoIcon}>i</span><p>이 신호만으로 사기 여부를 확정하지 않아요. 입력한 행동과 공식 자료를 함께 비교한 참고 결과입니다.</p></div>
            </div>
          </section>

          <section className={`${styles.panel} ${styles.casePanel}`}>
            <div className={styles.panelHeading}><div><span className={styles.sectionKicker}>02 · OFFICIAL CASES</span><h2>비슷한 공식 사례</h2></div><span className={styles.sourceBadge}>공식 자료</span></div>
            {similarCase ? <article className={styles.caseCard}><div className={styles.caseTop}><span>{similarCase.source_type ?? '공식 사례'}</span><small>{similarCase.similarity ? `유사도 ${Math.round(similarCase.similarity * 100)}%` : '참고 사례'}</small></div><h3>{similarCase.title}</h3><p>{similarCase.description}</p><div className={styles.caseMeta}><span>{similarCase.institution ?? '공식 기관'}</span><span>{similarCase.published_at ?? ''}</span>{similarCase.source_url ? <a href={similarCase.source_url} target="_blank" rel="noreferrer">출처 보기 ›</a> : <span>출처 정보 없음</span>}</div></article> : <p className={styles.emptyText}>비슷한 공식 사례가 없어요. 신고 도우미에서 필요한 자료를 확인해 주세요.</p>}
            {externalLookupContent}
          </section>

          <section className={`${styles.panel} ${styles.routePanel}`}>
            <div className={styles.panelHeading}><div><span className={styles.sectionKicker}>03 · YOUR SITUATION</span><h2>입력 내용 요약</h2></div><button className={styles.editButton} type="button" onClick={() => onOpenReportDraft()}>초안 확인</button></div>
            <div className={styles.summaryRows}><div><span>사건 분류</span><strong>{analysis.routing_analysis?.incident_types?.join(' · ') || '분석 결과에 포함된 상황'}</strong></div><div><span>추천 신고 경로</span><strong>{recommendedDraft ? draftLabel(recommendedDraft) : '추가 확인 필요'}</strong></div><div><span>분석 방식</span><strong>{analysis.routing_analysis?.analysis_mode === 'ai' ? 'AI + 규칙 분석' : '규칙 기반 안내'}</strong></div></div>
          </section>
        </div>
      )}

      {tab === 'report' && <section className={`${styles.panel} ${styles.fullPanel} ${styles.reportPanel}`}>
        <div className={styles.panelHeading}><div><span className={styles.sectionKicker}>REPORT ASSISTANT · LIVE DATA</span><h2>분석 결과와 연결된 신고 초안</h2></div><span className={styles.sourceBadge}>{drafts.length}개 관련 경로</span></div>
        {drafts.length === 0 ? <div className={styles.emptyState}><strong>신고 초안 데이터가 없어요.</strong><span>분석을 다시 실행하거나 기존 상세 결과에서 기관별 초안을 확인해 주세요.</span><button className={styles.primaryButton} type="button" onClick={() => onOpenReportDraft()}>기존 신고 초안 열기 →</button></div> : <>
          {recommendedDraft && <div className={styles.routeRecommendation}><div><span className={styles.routeLabel}>입력 내용 기준 추천 경로</span><strong>{draftLabel(recommendedDraft)}</strong><p>사건 유형에 맞는 경로를 먼저 안내합니다. 필요할 때 다른 기관 경로를 확인할 수 있어요.</p></div><span className={styles.recommendationPill}>우선 안내</span></div>}
          {drafts.length > 1 && <details className={styles.otherRoutesDetails}><summary>다른 기관 경로 보기 · {drafts.length - 1}개</summary><div className={styles.otherRoutesList} role="tablist" aria-label="다른 기관 경로 선택">{drafts.map(draft => <button key={draft.route_id} role="tab" aria-selected={activeDraft?.route_id === draft.route_id} className={activeDraft?.route_id === draft.route_id ? styles.otherRouteActive : styles.otherRoute} onClick={() => { setActiveDraftId(draft.route_id); setCopyState('idle'); setAiState('idle'); setEcrmDownloadState('idle'); setEcrmDownloadPageCount(0); setEcrmPreviewConfirmed(false) }} type="button">{draftLabel(draft)}{draft.route_id === recommendedDraft?.route_id && <small>추천</small>}</button>)}</div></details>}
          {activeDraft && <div className={styles.liveDraft}><div className={styles.liveDraftHeader}><div><span className={styles.routeLabel}>선택한 경로 신고 자료 · 직접 수정 가능</span><h3>{draftLabel(activeDraft)} <span className={styles.aiBadge}>AI 보조</span></h3></div><div className={styles.draftActions}><button className={styles.aiButton} type="button" onClick={() => void requestAiDraft()} disabled={aiState === 'loading'}>{aiState === 'loading' ? 'AI 정리 중…' : 'AI로 초안 정리'}</button><button className={styles.copyButton} type="button" onClick={() => void copyDraft(activeDraft)}>수정 내용 복사</button><button className={styles.editDraftButton} type="button" onClick={() => onOpenReportDraft(activeDraft.route_id)}>초안 편집 →</button></div></div><p className={styles.draftIntro}>분석 결과로 생성된 항목입니다. 아래에서 유형과 질문을 확인한 뒤, 공식 기관 화면에 제출하기 전에 사실관계를 다시 확인하세요.</p><ReportPreparationCard routeId={activeDraft.route_id} routeLabel={draftLabel(activeDraft)} officialUrl={activeRoute?.official_url} analysis={analysis} answers={answers} channels={channels} additionalInfo={additionalInfo} summaryText={activeDraftCopyText} /><div className={styles.editableDraftFields}>{Object.entries(activeDraftFields).map(([label, value]) => activeDraft.route_id.startsWith('KISA_') && label === '증거자료' ? null : <label key={label}><span>{label}</span><textarea value={value} onChange={event => updateDraftField(label, event.target.value)} rows={value.length > 90 ? 4 : 2} /></label>)}</div>{activeDraft.missing_fields.length > 0 && <p className={styles.missingFields}>추가 확인 필요: {activeDraft.missing_fields.join(' · ')}</p>}{activeDraft.route_id === 'ECRM' && <details className={styles.ecrmAttachmentCard}><summary><span><strong>ECRM 증거자료 JPG 만들기</strong><small>수정한 초안을 1MB 이하 JPG로 변환해 기타 첨부에 올릴 수 있어요.</small></span><b>{Math.round(ECRM_IMAGE_MAX_BYTES / 1024 / 1024)}MB 이하</b></summary><div className={styles.ecrmAttachmentBody}><ol><li>미리보기에서 사실관계와 누락 항목을 확인합니다.</li><li>확인한 뒤 JPG를 내려받습니다.</li><li>ECRM &gt; 증거자료 &gt; ③ 기타 첨부에 올립니다.</li></ol><pre>{activeDraftCopyText}</pre><label className={styles.reviewCheck}><input type="checkbox" checked={ecrmPreviewConfirmed} onChange={event => setEcrmPreviewConfirmed(event.target.checked)} /><span>미리보기의 사실관계와 누락 항목을 확인했으며 이 내용으로 JPG를 생성합니다.</span></label><button className={styles.primaryButton} type="button" disabled={!ecrmPreviewConfirmed || ecrmDownloadState === 'loading'} onClick={() => void downloadEcrmDraft()}>ECRM 첨부용 JPG 다운로드</button><p role="status" aria-live="polite" className={styles.copyStatus}>{ecrmDownloadState === 'success' && `ECRM 첨부용 JPG ${ecrmDownloadPageCount}개를 생성했습니다. 기타 첨부에 올려주세요.`}{ecrmDownloadState === 'error' && 'JPG를 만들지 못했어요. 내용을 줄이거나 브라우저 다운로드 설정을 확인해 주세요.'}</p></div></details>}<label className={styles.reviewCheck}><input type="checkbox" /><span>공식 기관에 제출하기 전 수정한 사실관계와 첨부자료를 다시 확인하겠습니다.</span></label><p role="status" aria-live="polite" className={styles.copyStatus}>{aiState === 'success' && 'AI가 확인된 사실 항목만 다시 정리했습니다. 원본과 대조해 주세요.'}{aiState === 'error' && 'AI 초안을 불러오지 못했어요. 입력란은 계속 직접 수정할 수 있습니다.'}{copyState === 'success' && '수정한 초안을 복사했습니다. 공식 기관 화면에서 사실관계를 확인한 뒤 제출하세요.'}{copyState === 'error' && '복사하지 못했어요. 화면의 내용을 직접 선택해 복사해 주세요.'}</p></div>}
        </>}
      </section>}
    </section>
  )
}
