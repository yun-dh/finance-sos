'use client'

import { useState } from 'react'
import { HIDDEN_REGISTRATION_ROUTE_IDS, type RouteDraft, type RouteId, type RouteRecommendation, type RoutingAnalysis } from '../lib/api'
import RouteEvidenceDisclosure, { officialActionLabel } from './RouteEvidenceDisclosure'

interface RoutingPanelProps {
  routing: RoutingAnalysis
  drafts: RouteDraft[]
  selectedRouteIds: Set<RouteId>
  onToggleRoute: (routeId: RouteId) => void
  onOpenRegistration: (routeId: RouteId) => void
}

const URGENCY_LABELS: Record<RouteRecommendation['urgency'], string> = {
  critical: '긴급',
  high: '우선 확인',
  normal: '상담·신고',
  low: '참고',
}

const URGENCY_COLORS: Record<RouteRecommendation['urgency'], { background: string; border: string; text: string }> = {
  critical: { background: '#FEF2F2', border: '#FCA5A5', text: '#991B1B' },
  high: { background: '#FFF7ED', border: '#FDBA74', text: '#9A3412' },
  normal: { background: '#F8FAFC', border: '#CBD5E1', text: '#334155' },
  low: { background: '#F8FAFC', border: '#E2E8F0', text: '#64748B' },
}

const IMMEDIATE_ROUTE_IDS = new Set<RouteId>(['VOICE_PHISHING_1394'])

const INCIDENT_TYPE_LABELS: Record<string, string> = {
  confirmed_transfer_loss: '확인된 송금 피해',
  personal_information_exposure: '개인정보 노출',
  credential_exposure: '인증·로그인 정보 노출',
  identity_exposure: '신분증·명의정보 노출',
  financial_loss: '금전 피해',
}

function incidentTypeLabel(value: string): string {
  const normalized = value.trim()
  if (INCIDENT_TYPE_LABELS[normalized]) return INCIDENT_TYPE_LABELS[normalized]
  return /^[a-z0-9_ -]+$/i.test(normalized) ? '확인 필요한 분류' : normalized
}

const SUBTYPE_LABELS: Record<string, string> = {
  privacy: '개인정보 침해·유출',
  security_incident: '침해사고',
  caller_id_spoofing: '발신번호 거짓표시',
  spam: '불법스팸',
}

function subtypeLabel(value: string): string {
  return SUBTYPE_LABELS[value] ?? (/^[a-z0-9_ -]+$/i.test(value) ? '기관 분류' : value)
}

function DraftPreview({ draft }: { draft: RouteDraft }) {
  const [copyState, setCopyState] = useState<'idle' | 'success' | 'error'>('idle')

  const copyDraft = async () => {
    try {
      await navigator.clipboard.writeText(draft.copy_text)
      setCopyState('success')
    } catch {
      setCopyState('error')
    }
  }

  return (
    <div style={{ marginTop: 14, paddingTop: 14, borderTop: '1px solid #E2E8F0' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', gap: 12, alignItems: 'center' }}>
        <strong style={{ fontSize: 13, color: '#334155' }}>이 경로에 필요한 신고 자료 초안</strong>
        <button
          type="button"
          onClick={() => void copyDraft()}
          style={{ border: '1px solid #BFDBFE', background: '#EFF6FF', color: '#1D4ED8', borderRadius: 7, padding: '6px 9px', cursor: 'pointer', fontSize: 12, fontWeight: 700 }}
        >
          초안 복사
        </button>
      </div>
      <dl style={{ display: 'grid', gridTemplateColumns: 'minmax(108px, 0.35fr) 1fr', gap: '7px 12px', margin: '10px 0 0' }}>
        {Object.entries(draft.fields).map(([label, value]) => (
          <div key={label} style={{ display: 'contents' }}>
            <dt style={{ color: '#64748B', fontSize: 12 }}>{label}</dt>
            <dd style={{ margin: 0, color: '#334155', fontSize: 13, lineHeight: 1.45, wordBreak: 'break-word' }}>{value}</dd>
          </div>
        ))}
      </dl>
      {draft.missing_fields.length > 0 && (
        <p style={{ margin: '10px 0 0', color: '#9A3412', fontSize: 12, lineHeight: 1.5 }}>
          추가 확인 필요: {draft.missing_fields.join(' · ')}
        </p>
      )}
      <p role="status" aria-live="polite" style={{ minHeight: 18, margin: '7px 0 0', color: copyState === 'error' ? '#B91C1C' : '#166534', fontSize: 12 }}>
        {copyState === 'success' && '초안을 복사했습니다. 공식 기관 화면에서 사실관계를 확인한 뒤 제출하세요.'}
        {copyState === 'error' && '복사하지 못했습니다. 초안 내용을 직접 선택해 복사해주세요.'}
      </p>
    </div>
  )
}

function RouteCard({ route, draft, selected, onToggle, onOpenRegistration }: {
  route: RouteRecommendation
  draft?: RouteDraft
  selected: boolean
  onToggle: () => void
  onOpenRegistration: () => void
}) {
  const colors = URGENCY_COLORS[route.urgency]
  return (
    <article style={{ border: `1px solid ${route.applicable ? colors.border : '#E2E8F0'}`, borderRadius: 12, padding: '16px 18px', background: route.applicable ? colors.background : '#FFFFFF' }}>
      <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', gap: 14 }}>
        <div>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, alignItems: 'center', marginBottom: 5 }}>
            <span style={{ color: route.applicable ? colors.text : '#64748B', fontSize: 12, fontWeight: 800 }}>{route.applicable ? '추천' : '직접 선택 가능'}</span>
            <span style={{ color: colors.text, fontSize: 12, fontWeight: 800 }}>{URGENCY_LABELS[route.urgency]}</span>
            {route.subtype && <span style={{ color: '#64748B', fontSize: 12 }}>· {subtypeLabel(route.subtype)}</span>}
          </div>
          <h5 style={{ margin: 0, color: '#0F1923', fontSize: 16, lineHeight: 1.45 }}>{route.label}</h5>
        </div>
        <button
          type="button"
          aria-pressed={selected}
          onClick={onToggle}
          style={{ flexShrink: 0, minWidth: 76, border: `1px solid ${selected ? '#1B4FD8' : '#CBD5E1'}`, background: selected ? '#1B4FD8' : '#FFFFFF', color: selected ? '#FFFFFF' : '#334155', borderRadius: 8, padding: '7px 10px', cursor: 'pointer', fontSize: 12, fontWeight: 800 }}
        >
          {selected ? '선택됨' : '선택'}
        </button>
      </div>
      <p style={{ margin: '9px 0 0', color: '#475569', fontSize: 13, lineHeight: 1.55 }}>{route.reasons[0] ?? '현재 자료만으로는 우선 추천하지 않았습니다. 필요하면 직접 선택해 초안을 확인할 수 있습니다.'}</p>
      {route.recommended_actions.length > 0 && (
        <details style={{ marginTop: 10, color: '#334155', fontSize: 13, lineHeight: 1.55 }}>
          <summary style={{ color: '#1D4ED8', cursor: 'pointer', fontWeight: 800 }}>다음 행동 보기</summary>
          <ul style={{ margin: '6px 0 0', paddingLeft: 18 }}>
            {route.recommended_actions.map(action => <li key={action}>{action}</li>)}
          </ul>
        </details>
      )}
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, alignItems: 'center', marginTop: 11 }}>
        {route.contact && <span style={{ color: '#1D4ED8', fontSize: 12, fontWeight: 700 }}>{route.contact}</span>}
        {route.official_url && <a href={route.official_url} target="_blank" rel="noreferrer" style={{ display: 'inline-flex', alignItems: 'center', minHeight: 40, padding: '8px 12px', color: '#FFFFFF', background: '#1D4ED8', border: '1px solid #1D4ED8', borderRadius: 8, fontSize: 13, fontWeight: 800, textDecoration: 'none' }}>{officialActionLabel(route.route_id)} ↗</a>}
        <RouteEvidenceDisclosure route={route} />
      </div>
      {route.missing_fields.length > 0 && (
        <p style={{ margin: '9px 0 0', color: '#9A3412', fontSize: 12, lineHeight: 1.5 }}>확인되지 않은 항목: {route.missing_fields.join(' · ')}</p>
      )}
      {selected && draft && (
        <>
          <button
            type="button"
            onClick={onOpenRegistration}
            style={{ marginTop: 13, border: 'none', background: 'transparent', color: '#1D4ED8', padding: 0, cursor: 'pointer', fontSize: 12, fontWeight: 800 }}
          >
            피해 등록·신고 탭에서 이 경로 자료 열기 →
          </button>
          <DraftPreview draft={draft} />
        </>
      )}
    </article>
  )
}

export default function RoutingPanel({ routing, drafts, selectedRouteIds, onToggleRoute, onOpenRegistration }: RoutingPanelProps) {
  const draftByRoute = new Map(drafts.map(draft => [draft.route_id, draft]))
  const visibleRoutes = routing.routes.filter(route => !HIDDEN_REGISTRATION_ROUTE_IDS.has(route.route_id))
  const immediateRoutes = visibleRoutes.filter(route => IMMEDIATE_ROUTE_IDS.has(route.route_id) && route.applicable)
  const reportRoutes = visibleRoutes.filter(route => !IMMEDIATE_ROUTE_IDS.has(route.route_id))

  return (
    <section style={{ marginBottom: 40, padding: '22px 24px', background: '#FFFFFF', border: '1px solid #BFDBFE', borderRadius: 14 }} aria-labelledby="routing-title">
      <div style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'flex-start', gap: 14 }}>
        <div>
          <p style={{ margin: '0 0 5px', color: '#1D4ED8', fontSize: 13, fontWeight: 800 }}>증거 → 사실 → 복수 경로</p>
          <h3 id="routing-title" style={{ margin: 0, color: '#0F1923', fontSize: 20 }}>신고·상담 경로를 확인하세요</h3>
        </div>
        <span style={{ padding: '5px 9px', borderRadius: 999, background: '#EEF3FF', color: '#1D4ED8', fontSize: 12, fontWeight: 800 }}>
          {routing.analysis_mode === 'ai' ? 'AI + 규칙 분석' : '사실 기반 규칙 분석'}
        </span>
      </div>
      <p style={{ margin: '12px 0 0', color: '#475569', fontSize: 14, lineHeight: 1.65 }}>{routing.summary}</p>
      {routing.incident_types.length > 0 && (
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 7, marginTop: 12 }}>
          {routing.incident_types.map(type => <span key={type} style={{ padding: '5px 9px', borderRadius: 999, background: '#F1F5F9', color: '#334155', fontSize: 12, fontWeight: 700 }}>{incidentTypeLabel(type)}</span>)}
        </div>
      )}
      {immediateRoutes.length > 0 && (
        <div style={{ marginTop: 20 }}>
          <h4 style={{ margin: '0 0 10px', color: '#991B1B', fontSize: 15 }}>지금 바로 해야 할 조치</h4>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            {immediateRoutes.map(route => <RouteCard key={route.route_id} route={route} draft={draftByRoute.get(route.route_id)} selected={selectedRouteIds.has(route.route_id)} onToggle={() => onToggleRoute(route.route_id)} onOpenRegistration={() => onOpenRegistration(route.route_id)} />)}
          </div>
        </div>
      )}
      <div style={{ marginTop: 20 }}>
        <h4 style={{ margin: '0 0 10px', color: '#334155', fontSize: 15 }}>신고·상담 가능한 기관</h4>
        <p style={{ margin: '0 0 10px', color: '#64748B', fontSize: 13, lineHeight: 1.55 }}>추천 결과를 참고하되, 필요한 기관은 직접 선택할 수 있습니다. 선택하면 해당 기관용 자료 초안이 열립니다.</p>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
          {reportRoutes.map(route => <RouteCard key={route.route_id} route={route} draft={draftByRoute.get(route.route_id)} selected={selectedRouteIds.has(route.route_id)} onToggle={() => onToggleRoute(route.route_id)} onOpenRegistration={() => onOpenRegistration(route.route_id)} />)}
        </div>
      </div>
      {routing.unknown_fields.length > 0 && (
        <p style={{ margin: '14px 0 0', padding: '10px 12px', borderRadius: 8, background: '#FFFBEB', color: '#92400E', fontSize: 12, lineHeight: 1.55 }}>
          추가 확인이 필요한 정보가 있습니다: {routing.unknown_fields.join(' · ')}. OCR이 낮은 확신도로 읽은 값은 원본과 대조해주세요.
        </p>
      )}
      <p style={{ margin: '14px 0 0', color: '#64748B', fontSize: 12, lineHeight: 1.55 }}>AI 추천은 법률 판단이나 자동 접수가 아닙니다. 개인정보·계좌정보가 포함된 초안은 공식 기관에 제출하기 전에 반드시 직접 확인하세요.</p>
    </section>
  )
}
