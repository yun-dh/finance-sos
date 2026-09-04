'use client'

import { useState } from 'react'
import type { AnalysisResult, RouteDraft, RouteId } from '../../lib/api'
import styles from './design-preview.module.css'

type Tab = 'summary' | 'actions' | 'report'

interface ResultsDashboardProps {
  analysis: AnalysisResult
  onOpenReportDraft: (routeId?: RouteId) => void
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

function draftLabel(draft: RouteDraft): string {
  return routeLabels[draft.route_id] ?? draft.title
}

function riskClass(level: AnalysisResult['risk_level']): string {
  return level === 'urgent' ? styles.urgentNumber : level === 'caution' ? styles.cautionNumber : styles.unclearNumber
}

export default function ResultsDashboard({ analysis, onOpenReportDraft }: ResultsDashboardProps) {
  const [tab, setTab] = useState<Tab>('summary')
  const [checked, setChecked] = useState<string[]>([])
  const [copyState, setCopyState] = useState<'idle' | 'success' | 'error'>('idle')
  const [activeDraftId, setActiveDraftId] = useState<RouteId | null>(analysis.route_drafts?.[0]?.route_id ?? null)

  const actions = analysis.actions.slice(0, 3)
  const drafts = analysis.route_drafts ?? []
  const activeDraft = drafts.find(draft => draft.route_id === activeDraftId) ?? drafts[0]
  const signals = analysis.signals.slice(0, 4)
  const similarCase = analysis.similar_cases[0]
  const level = analysis.risk_level

  const toggleCheck = (actionId: string) => {
    setChecked(current => current.includes(actionId) ? current.filter(item => item !== actionId) : [...current, actionId])
  }

  const copyDraft = async (draft: RouteDraft) => {
    setCopyState('idle')
    try {
      if (!navigator.clipboard?.writeText) throw new Error('Clipboard unavailable')
      await navigator.clipboard.writeText(draft.copy_text)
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
        <button className={tab === 'actions' ? styles.activeTab : ''} onClick={() => setTab('actions')} type="button">지금 할 일 <b>{actions.length}</b></button>
        <button className={tab === 'report' ? styles.activeTab : ''} onClick={() => setTab('report')} type="button">신고 도우미 <b>{drafts.length}</b></button>
      </nav>

      {tab === 'summary' && (
        <div className={styles.dashboardGrid}>
          <section className={`${styles.panel} ${styles.actionPanel}`}>
            <div className={styles.panelHeading}><div><span className={styles.sectionKicker}>01 · PRIORITY ACTIONS</span><h2>가장 먼저 할 일</h2></div><span className={styles.timeBadge}>지금 바로</span></div>
            <div className={styles.actionList}>
              {actions.length === 0 ? <p className={styles.emptyText}>분석에서 대응 방안을 찾지 못했어요. 공식 기관에 확인해 주세요.</p> : actions.map((action, index) => <button key={action.action_id} type="button" className={styles.actionRow} onClick={() => toggleCheck(action.action_id)}>
                <span className={`${styles.number} ${index === 0 ? styles.urgentNumber : ''}`}>{checked.includes(action.action_id) ? '✓' : `0${index + 1}`}</span>
                <span className={styles.actionText}><strong className={checked.includes(action.action_id) ? styles.done : ''}>{action.title}</strong><small>{action.description}</small></span>
                <span className={styles.chevron}>›</span>
              </button>)}
            </div>
            <p className={styles.panelHint}>완료한 항목을 눌러 체크해 보세요.</p>
          </section>

          <section className={`${styles.panel} ${styles.signalPanel}`}>
            <div className={styles.panelHeading}><div><span className={styles.sectionKicker}>02 · WHY THIS RESULT</span><h2>확인된 위험 신호</h2></div><span className={styles.signalCount}>{signals.length}개</span></div>
            <div className={styles.signalCloud}>{signals.length > 0 ? signals.map((signal, index) => <span className={index < 2 ? styles.warmSignal : ''} key={signal.title}>{signal.title}</span>) : <span>추가 확인 필요</span>}</div>
            <div className={styles.signalNote}><span className={styles.infoIcon}>i</span><p>이 신호만으로 사기 여부를 확정하지 않아요. 입력한 행동과 공식 자료를 함께 비교한 참고 결과입니다.</p></div>
          </section>

          <section className={`${styles.panel} ${styles.casePanel}`}>
            <div className={styles.panelHeading}><div><span className={styles.sectionKicker}>03 · OFFICIAL CASES</span><h2>비슷한 공식 사례</h2></div><span className={styles.sourceBadge}>공식 자료</span></div>
            {similarCase ? <article className={styles.caseCard}><div className={styles.caseTop}><span>{similarCase.source_type ?? '공식 사례'}</span><small>{similarCase.similarity ? `유사도 ${Math.round(similarCase.similarity * 100)}%` : '참고 사례'}</small></div><h3>{similarCase.title}</h3><p>{similarCase.description}</p><div className={styles.caseMeta}><span>{similarCase.institution ?? '공식 기관'}</span><span>{similarCase.published_at ?? ''}</span>{similarCase.source_url ? <a href={similarCase.source_url} target="_blank" rel="noreferrer">출처 보기 ›</a> : <span>출처 정보 없음</span>}</div></article> : <p className={styles.emptyText}>비슷한 공식 사례가 없어요. 아래 대응 방안을 확인해 주세요.</p>}
          </section>

          <section className={`${styles.panel} ${styles.routePanel}`}>
            <div className={styles.panelHeading}><div><span className={styles.sectionKicker}>04 · YOUR SITUATION</span><h2>입력 내용 요약</h2></div><button className={styles.editButton} type="button" onClick={() => onOpenReportDraft()}>초안 확인</button></div>
            <div className={styles.summaryRows}><div><span>사건 분류</span><strong>{analysis.routing_analysis?.incident_types?.join(' · ') || '분석 결과에 포함된 상황'}</strong></div><div><span>신고 자료</span><strong>{drafts.length > 0 ? `${drafts.length}개 경로 준비됨` : '추가 확인 필요'}</strong></div><div><span>분석 방식</span><strong>{analysis.routing_analysis?.analysis_mode === 'ai' ? 'AI + 규칙 분석' : '규칙 기반 안내'}</strong></div></div>
          </section>
        </div>
      )}

      {tab === 'actions' && <section className={`${styles.panel} ${styles.fullPanel}`}><div className={styles.panelHeading}><div><span className={styles.sectionKicker}>PRIORITY ACTIONS</span><h2>대응 체크리스트</h2></div><span className={styles.timeBadge}>{checked.length} / {actions.length} 완료</span></div><div className={styles.actionList}>{actions.map((action, index) => <button key={action.action_id} type="button" className={styles.actionRow} onClick={() => toggleCheck(action.action_id)}><span className={`${styles.number} ${index === 0 ? styles.urgentNumber : ''}`}>{checked.includes(action.action_id) ? '✓' : `0${index + 1}`}</span><span className={styles.actionText}><strong className={checked.includes(action.action_id) ? styles.done : ''}>{action.title}</strong><small>{action.description}</small></span><span className={styles.chevron}>›</span></button>)}</div><div className={styles.disclaimer}>피해가 발생했다면 서비스 결과를 기다리지 말고 거래 금융회사와 경찰에 바로 연락하세요.</div></section>}

      {tab === 'report' && <section className={`${styles.panel} ${styles.fullPanel} ${styles.reportPanel}`}>
        <div className={styles.panelHeading}><div><span className={styles.sectionKicker}>REPORT ASSISTANT · LIVE DATA</span><h2>분석 결과와 연결된 신고 초안</h2></div><span className={styles.sourceBadge}>{drafts.length}개 경로</span></div>
        {drafts.length === 0 ? <div className={styles.emptyState}><strong>신고 초안 데이터가 없어요.</strong><span>분석을 다시 실행하거나 기존 상세 결과에서 기관별 초안을 확인해 주세요.</span><button className={styles.primaryButton} type="button" onClick={() => onOpenReportDraft()}>기존 신고 초안 열기 →</button></div> : <>
          <div className={styles.draftTabs} role="tablist" aria-label="신고 초안 경로 선택">{drafts.map(draft => <button key={draft.route_id} role="tab" aria-selected={activeDraft?.route_id === draft.route_id} className={activeDraft?.route_id === draft.route_id ? styles.draftTabActive : styles.draftTab} onClick={() => { setActiveDraftId(draft.route_id); setCopyState('idle') }} type="button">{draftLabel(draft)}</button>)}</div>
          {activeDraft && <div className={styles.liveDraft}><div className={styles.liveDraftHeader}><div><span className={styles.routeLabel}>선택한 경로 신고 자료</span><h3>{draftLabel(activeDraft)}</h3></div><div className={styles.draftActions}><button className={styles.copyButton} type="button" onClick={() => void copyDraft(activeDraft)}>초안 복사</button><button className={styles.primaryButton} type="button" onClick={() => onOpenReportDraft(activeDraft.route_id)}>상세 작성 →</button></div></div><p className={styles.draftIntro}>분석 결과로 생성된 항목입니다. 공식 기관 화면에 제출하기 전에 사실관계를 직접 확인하세요.</p><dl className={styles.draftFields}>{Object.entries(activeDraft.fields).map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value || '입력되지 않음'}</dd></div>)}</dl>{activeDraft.missing_fields.length > 0 && <p className={styles.missingFields}>추가 확인 필요: {activeDraft.missing_fields.join(' · ')}</p>}<p role="status" aria-live="polite" className={styles.copyStatus}>{copyState === 'success' && '초안을 복사했습니다. 공식 기관 화면에서 사실관계를 확인한 뒤 제출하세요.'}{copyState === 'error' && '복사하지 못했어요. 화면의 내용을 직접 선택해 복사해 주세요.'}</p></div>}
        </>}
      </section>}
    </section>
  )
}
