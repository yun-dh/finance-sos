'use client'

import { useEffect, useState, type ReactNode } from 'react'
import { requestReportDraft, type AnalysisAnswer, type AnalysisResult, type ReportDraftFacts, type RouteDraft, type RouteId, type SituationType } from '../../lib/api'
import { createEcrmDraftImages, ECRM_IMAGE_MAX_BYTES, localDateStamp, triggerDownload } from '../../lib/ecrm-draft-files'
import styles from './design-preview.module.css'

type Tab = 'summary' | 'actions' | 'report'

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

interface RoutePreparationGuidance {
  required: string[]
  recommended: string[]
  note: string
}

const ROUTE_PREPARATION: Record<RouteId, RoutePreparationGuidance> = {
  ECRM: {
    required: ['본인 확인용 신분증', '피해 일시·금액·장소', '상대방 정보와 피해 경위'],
    recommended: ['이체확인증·계좌번호·대화·통화 기록', '초안 내용을 만든 ECRM 첨부용 JPG'],
    note: 'ECRM에서 요구하는 입력란을 직접 작성하고, 추가 자료는 증거자료의 기타 첨부에 올립니다.',
  },
  KISA_PRIVACY: {
    required: ['침해·유출 일시', '유출 주체 또는 상대방', '노출된 개인정보 종류', '침해 사실을 확인할 수 있는 캡처'],
    recommended: ['유출 경로 URL·서비스명', '이체 내역 또는 관련 대화 원본'],
    note: '개인정보가 언제, 어디에서, 어떤 주체에 의해 노출됐는지 확인할 수 있게 준비합니다.',
  },
  KISA_SECURITY: {
    required: ['침해 발생 시각', '침해 대상 기기·시스템·서비스', '악성 URL·앱 또는 침해 화면'],
    recommended: ['로그·경보·오류 화면', '비밀번호 변경·차단 등 현재 조치 내역'],
    note: '침해사고의 시점과 대상, 확인된 증상을 기술 자료와 함께 제출할 수 있게 정리합니다.',
  },
  KISA_CALLER_ID_SPOOFING: {
    required: ['상대방에게 표시된 발신번호', '수신 일시', '통화기록 또는 문자 화면 캡처'],
    recommended: ['통화 녹음 원본', '상대방이 주장한 기관·요구 내용'],
    note: '발신번호가 거짓으로 표시됐다고 판단한 근거와 수신 당시 화면을 우선 확인합니다.',
  },
  KISA_SPAM: {
    required: ['발신번호 또는 발신자', '수신 일시', '문자·메일 등 스팸 내용 원본'],
    recommended: ['메시지 전체 화면 캡처', '메시지에 포함된 URL·첨부파일 정보'],
    note: '발신자·수신 시각·메시지 내용이 한 화면 또는 원본 자료에서 확인되도록 준비합니다.',
  },
  VOICE_PHISHING_1394: {
    required: ['통화·문자 내용과 발신번호', '피해 일시·금액', '계좌·이체 내역 또는 전달한 정보'],
    recommended: ['통화 녹음·문자 캡처', '상대방이 사칭한 기관과 요구 사항'],
    note: '1394 상담원이 사실관계를 확인할 수 있도록 통화 흐름과 실제로 한 행동을 시간순으로 정리합니다.',
  },
  FINANCIAL_PAYMENT_STOP: {
    required: ['송금·결제 일시와 금액', '피해 계좌·금융회사', '거래 내역 또는 결제 승인 자료'],
    recommended: ['상대방 연락처·계좌번호', '추가 이체를 막기 위해 확인한 현재 조치'],
    note: '지급정지 가능 여부는 거래 금융회사에 즉시 문의하고, 본인 확인 절차와 추가 안내를 따릅니다.',
  },
}

function draftLabel(draft: RouteDraft): string {
  return routeLabels[draft.route_id] ?? draft.title
}

function riskClass(level: AnalysisResult['risk_level']): string {
  return level === 'urgent' ? styles.urgentNumber : level === 'caution' ? styles.cautionNumber : styles.unclearNumber
}

const PREPARATION_ITEMS = [
  '피해 일시·금액을 원본 자료와 확인했어요',
  '상대방 연락처·계좌번호를 확인했어요',
  '대화·통화·이체 내역 등 증거를 준비했어요',
]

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
  const actions = analysis.actions.slice(0, 3)
  const drafts = analysis.route_drafts ?? []
  const [tab, setTab] = useState<Tab>('summary')
  const [checked, setChecked] = useState<string[]>([])
  const [prepared, setPrepared] = useState<string[]>([])
  const [copyState, setCopyState] = useState<'idle' | 'success' | 'error'>('idle')
  const [aiState, setAiState] = useState<'idle' | 'loading' | 'success' | 'error'>('idle')
  const [ecrmDownloadState, setEcrmDownloadState] = useState<'idle' | 'loading' | 'success' | 'error'>('idle')
  const [ecrmDownloadPageCount, setEcrmDownloadPageCount] = useState(0)
  const [ecrmPreviewConfirmed, setEcrmPreviewConfirmed] = useState(false)
  const [activeDraftId, setActiveDraftId] = useState<RouteId | null>(analysis.route_drafts?.[0]?.route_id ?? null)
  const [draftFieldsByRoute, setDraftFieldsByRoute] = useState<Record<string, Record<string, string>>>(() =>
    Object.fromEntries(drafts.map(draft => [draft.route_id, { ...draft.fields }])) as Record<string, Record<string, string>>,
  )
  const activeDraft = drafts.find(draft => draft.route_id === activeDraftId) ?? drafts[0]
  const activeDraftFields = activeDraft ? draftFieldsByRoute[activeDraft.route_id] ?? activeDraft.fields : {}
  const activeRoute = activeDraft ? analysis.routing_analysis?.routes.find(route => route.route_id === activeDraft.route_id) : undefined
  const activeDraftCopyText = activeDraft ? createEditableCopyText(activeDraft, activeDraftFields) : ''
  const preparationGuidance = activeDraft ? ROUTE_PREPARATION[activeDraft.route_id] : undefined
  const signals = analysis.signals.slice(0, 4)
  const similarCase = analysis.similar_cases[0]
  const level = analysis.risk_level
  const currentActionIndex = actions.findIndex(action => !checked.includes(action.action_id))

  useEffect(() => {
    setActiveDraftId(drafts[0]?.route_id ?? null)
    setDraftFieldsByRoute(Object.fromEntries(drafts.map(draft => [draft.route_id, { ...draft.fields }])) as Record<string, Record<string, string>>)
    setChecked([])
    setPrepared([])
    setCopyState('idle')
    setAiState('idle')
    setEcrmDownloadState('idle')
    setEcrmDownloadPageCount(0)
    setEcrmPreviewConfirmed(false)
  }, [analysis])

  const toggleCheck = (actionId: string) => {
    setChecked(current => current.includes(actionId) ? current.filter(item => item !== actionId) : [...current, actionId])
  }

  const togglePreparation = (item: string) => {
    setPrepared(current => current.includes(item) ? current.filter(value => value !== item) : [...current, item])
  }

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
          <p className={styles.heroCopy}>{analysis.summary}<br />아래 순서대로 하나씩 확인해 보세요.</p>
        </div>
        <div className={`${styles.scoreCard} ${styles.dynamicScoreCard}`} aria-label={`위험도 ${riskLabels[level]}`}>
          <div className={`${styles.scoreRing} ${riskClass(level)}`}><span>{riskLabels[level]}</span><strong>!</strong><small>분석 결과</small></div>
          <div><p>현재 위험도</p><span>공식 자료와 입력 내용을 비교했어요</span></div>
        </div>
      </div>

      <nav className={styles.tabs} aria-label="새 결과 화면 보기">
        <button className={tab === 'summary' ? styles.activeTab : ''} onClick={() => setTab('summary')} type="button">한눈에 보기</button>
        <button className={tab === 'actions' ? styles.activeTab : ''} onClick={() => setTab('actions')} type="button">대응 방안 <b>{actions.length}</b></button>
        <button className={tab === 'report' ? styles.activeTab : ''} onClick={() => setTab('report')} type="button">신고 도우미 <b>{drafts.length}</b></button>
      </nav>

      {tab === 'summary' && (
        <div className={styles.dashboardGrid}>
          <section className={`${styles.panel} ${styles.actionPanel}`}>
            <div className={styles.panelHeading}><div><span className={styles.sectionKicker}>01 · RESPONSE PLAN</span><h2>대응 방안</h2></div><span className={styles.timeBadge}>순서대로</span></div>
            <div className={styles.actionList}>
              {actions.length === 0 ? <p className={styles.emptyText}>분석에서 대응 방안을 찾지 못했어요. 공식 기관에 확인해 주세요.</p> : actions.map((action, index) => <button key={action.action_id} type="button" className={styles.actionRow} aria-pressed={checked.includes(action.action_id)} onClick={() => toggleCheck(action.action_id)}>
                <span className={`${styles.number} ${checked.includes(action.action_id) ? styles.completedNumber : index === currentActionIndex ? styles.currentNumber : ''}`}>{checked.includes(action.action_id) ? '✓' : `0${index + 1}`}</span>
                <span className={styles.actionText}><strong className={checked.includes(action.action_id) ? styles.done : ''}>{action.title}</strong><small>{action.description}</small></span>
                <span className={styles.chevron}>›</span>
              </button>)}
            </div>
            <p className={styles.panelHint}>완료한 항목을 누르면 다음 단계가 주황색으로 표시돼요.</p>
          </section>

          <section className={`${styles.panel} ${styles.signalPanel}`}>
            <div className={styles.panelHeading}><div><span className={styles.sectionKicker}>02 · WHY THIS RESULT</span><h2>확인된 위험 신호</h2></div><span className={styles.signalCount}>{signals.length}개</span></div>
            <div className={styles.signalCloud}>{signals.length > 0 ? signals.map((signal, index) => <span className={index < 2 ? styles.warmSignal : ''} key={signal.title}>{signal.title}</span>) : <span>추가 확인 필요</span>}</div>
            <div className={styles.signalNote}><span className={styles.infoIcon}>i</span><p>이 신호만으로 사기 여부를 확정하지 않아요. 입력한 행동과 공식 자료를 함께 비교한 참고 결과입니다.</p></div>
          </section>

          <section className={`${styles.panel} ${styles.casePanel}`}>
            <div className={styles.panelHeading}><div><span className={styles.sectionKicker}>03 · OFFICIAL CASES</span><h2>비슷한 공식 사례</h2></div><span className={styles.sourceBadge}>공식 자료</span></div>
            {similarCase ? <article className={styles.caseCard}><div className={styles.caseTop}><span>{similarCase.source_type ?? '공식 사례'}</span><small>{similarCase.similarity ? `유사도 ${Math.round(similarCase.similarity * 100)}%` : '참고 사례'}</small></div><h3>{similarCase.title}</h3><p>{similarCase.description}</p><div className={styles.caseMeta}><span>{similarCase.institution ?? '공식 기관'}</span><span>{similarCase.published_at ?? ''}</span>{similarCase.source_url ? <a href={similarCase.source_url} target="_blank" rel="noreferrer">출처 보기 ›</a> : <span>출처 정보 없음</span>}</div></article> : <p className={styles.emptyText}>비슷한 공식 사례가 없어요. 아래 대응 방안을 확인해 주세요.</p>}
            {externalLookupContent}
          </section>

          <section className={`${styles.panel} ${styles.routePanel}`}>
            <div className={styles.panelHeading}><div><span className={styles.sectionKicker}>04 · YOUR SITUATION</span><h2>입력 내용 요약</h2></div><button className={styles.editButton} type="button" onClick={() => onOpenReportDraft()}>초안 확인</button></div>
            <div className={styles.summaryRows}><div><span>사건 분류</span><strong>{analysis.routing_analysis?.incident_types?.join(' · ') || '분석 결과에 포함된 상황'}</strong></div><div><span>신고 자료</span><strong>{drafts.length > 0 ? `${drafts.length}개 경로 준비됨` : '추가 확인 필요'}</strong></div><div><span>분석 방식</span><strong>{analysis.routing_analysis?.analysis_mode === 'ai' ? 'AI + 규칙 분석' : '규칙 기반 안내'}</strong></div></div>
          </section>
        </div>
      )}

      {tab === 'actions' && <section className={`${styles.panel} ${styles.fullPanel}`}><div className={styles.panelHeading}><div><span className={styles.sectionKicker}>RESPONSE PLAN</span><h2>대응 방안</h2></div><span className={styles.timeBadge}>{checked.length} / {actions.length} 완료</span></div><div className={styles.actionList}>{actions.map((action, index) => <button key={action.action_id} type="button" className={styles.actionRow} aria-pressed={checked.includes(action.action_id)} onClick={() => toggleCheck(action.action_id)}><span className={`${styles.number} ${checked.includes(action.action_id) ? styles.completedNumber : index === currentActionIndex ? styles.currentNumber : ''}`}>{checked.includes(action.action_id) ? '✓' : `0${index + 1}`}</span><span className={styles.actionText}><strong className={checked.includes(action.action_id) ? styles.done : ''}>{action.title}</strong><small>{action.description}</small></span><span className={styles.chevron}>›</span></button>)}</div><div className={styles.preparationBox}><div><span className={styles.sectionKicker}>NEXT · REPORT PREPARATION</span><h3>준비물을 확인한 후 신고 도우미로 이동하세요</h3><p>필요한 자료를 준비하면 기관별 신고 초안을 더 정확하게 완성할 수 있어요.</p></div><div className={styles.preparationList}>{PREPARATION_ITEMS.map(item => <label key={item} className={prepared.includes(item) ? styles.preparationChecked : ''}><input type="checkbox" checked={prepared.includes(item)} onChange={() => togglePreparation(item)} /><span>{item}</span></label>)}</div><button className={styles.primaryButton} type="button" disabled={prepared.length !== PREPARATION_ITEMS.length} onClick={() => setTab('report')}>준비 완료 · 신고 도우미로 이동 →</button></div><div className={styles.disclaimer}>피해가 발생했다면 서비스 결과를 기다리지 말고 거래 금융회사와 경찰에 바로 연락하세요.</div></section>}

      {tab === 'report' && <section className={`${styles.panel} ${styles.fullPanel} ${styles.reportPanel}`}>
        <div className={styles.panelHeading}><div><span className={styles.sectionKicker}>REPORT ASSISTANT · LIVE DATA</span><h2>분석 결과와 연결된 신고 초안</h2></div><span className={styles.sourceBadge}>{drafts.length}개 경로</span></div>
        {drafts.length === 0 ? <div className={styles.emptyState}><strong>신고 초안 데이터가 없어요.</strong><span>분석을 다시 실행하거나 기존 상세 결과에서 기관별 초안을 확인해 주세요.</span><button className={styles.primaryButton} type="button" onClick={() => onOpenReportDraft()}>기존 신고 초안 열기 →</button></div> : <>
          <div className={styles.draftTabs} role="tablist" aria-label="신고 초안 경로 선택">{drafts.map(draft => <button key={draft.route_id} role="tab" aria-selected={activeDraft?.route_id === draft.route_id} className={activeDraft?.route_id === draft.route_id ? styles.draftTabActive : styles.draftTab} onClick={() => { setActiveDraftId(draft.route_id); setCopyState('idle'); setAiState('idle'); setEcrmDownloadState('idle'); setEcrmDownloadPageCount(0); setEcrmPreviewConfirmed(false) }} type="button">{draftLabel(draft)}</button>)}</div>
          {activeDraft && <div className={styles.liveDraft}><div className={styles.liveDraftHeader}><div><span className={styles.routeLabel}>선택한 경로 신고 자료 · 직접 수정 가능</span><h3>{draftLabel(activeDraft)} <span className={styles.aiBadge}>AI 보조</span></h3></div><div className={styles.draftActions}><button className={styles.aiButton} type="button" onClick={() => void requestAiDraft()} disabled={aiState === 'loading'}>{aiState === 'loading' ? 'AI 정리 중…' : 'AI로 초안 정리'}</button><button className={styles.copyButton} type="button" onClick={() => void copyDraft(activeDraft)}>수정 내용 복사</button><button className={styles.editDraftButton} type="button" onClick={() => onOpenReportDraft(activeDraft.route_id)}>초안 편집 →</button>{activeRoute?.official_url && <a className={styles.primaryButton} href={activeRoute.official_url} target="_blank" rel="noreferrer">상세 작성 · 기관 신고 ↗</a>}</div></div><p className={styles.draftIntro}>분석 결과로 생성된 항목입니다. 각 항목을 직접 수정하거나 AI로 문장을 정리한 뒤, 공식 기관 화면에 제출하기 전에 사실관계를 다시 확인하세요.</p>{preparationGuidance && <details className={styles.requirementCard} open><summary><span>이 기관 신고에 필요한 자료</span><b>{preparationGuidance.required.length}개 핵심 확인</b></summary><p>{preparationGuidance.note}</p><div className={styles.requirementColumns}><div><h4>기본 확인</h4><ul>{preparationGuidance.required.map(item => <li key={item}>{item}</li>)}</ul></div><div><h4>있으면 좋은 자료</h4><ul>{preparationGuidance.recommended.map(item => <li key={item}>{item}</li>)}</ul></div></div></details>}<div className={styles.editableDraftFields}>{Object.entries(activeDraftFields).map(([label, value]) => <label key={label}><span>{label}</span><textarea value={value} onChange={event => updateDraftField(label, event.target.value)} rows={value.length > 90 ? 4 : 2} /></label>)}</div>{activeDraft.missing_fields.length > 0 && <p className={styles.missingFields}>추가 확인 필요: {activeDraft.missing_fields.join(' · ')}</p>}{activeDraft.route_id === 'ECRM' && <details className={styles.ecrmAttachmentCard}><summary><span><strong>ECRM 증거자료 JPG 만들기</strong><small>수정한 초안을 1MB 이하 JPG로 변환해 기타 첨부에 올릴 수 있어요.</small></span><b>{Math.round(ECRM_IMAGE_MAX_BYTES / 1024 / 1024)}MB 이하</b></summary><div className={styles.ecrmAttachmentBody}><ol><li>미리보기에서 사실관계와 누락 항목을 확인합니다.</li><li>확인한 뒤 JPG를 내려받습니다.</li><li>ECRM &gt; 증거자료 &gt; ③ 기타 첨부에 올립니다.</li></ol><pre>{activeDraftCopyText}</pre><label className={styles.reviewCheck}><input type="checkbox" checked={ecrmPreviewConfirmed} onChange={event => setEcrmPreviewConfirmed(event.target.checked)} /><span>미리보기의 사실관계와 누락 항목을 확인했으며 이 내용으로 JPG를 생성합니다.</span></label><button className={styles.primaryButton} type="button" disabled={!ecrmPreviewConfirmed || ecrmDownloadState === 'loading'} onClick={() => void downloadEcrmDraft()}>ECRM 첨부용 JPG 다운로드</button><p role="status" aria-live="polite" className={styles.copyStatus}>{ecrmDownloadState === 'success' && `ECRM 첨부용 JPG ${ecrmDownloadPageCount}개를 생성했습니다. 기타 첨부에 올려주세요.`}{ecrmDownloadState === 'error' && 'JPG를 만들지 못했어요. 내용을 줄이거나 브라우저 다운로드 설정을 확인해 주세요.'}</p></div></details>}<label className={styles.reviewCheck}><input type="checkbox" /><span>공식 기관에 제출하기 전 수정한 사실관계와 첨부자료를 다시 확인하겠습니다.</span></label><p role="status" aria-live="polite" className={styles.copyStatus}>{aiState === 'success' && 'AI가 확인된 사실 항목만 다시 정리했습니다. 원본과 대조해 주세요.'}{aiState === 'error' && 'AI 초안을 불러오지 못했어요. 입력란은 계속 직접 수정할 수 있습니다.'}{copyState === 'success' && '수정한 초안을 복사했습니다. 공식 기관 화면에서 사실관계를 확인한 뒤 제출하세요.'}{copyState === 'error' && '복사하지 못했어요. 화면의 내용을 직접 선택해 복사해 주세요.'}</p></div>}
        </>}
      </section>}
    </section>
  )
}
