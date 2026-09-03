'use client'

import { useEffect, useMemo, useState, type ReactNode } from 'react'
import type { RouteDraft, RouteId, RouteRecommendation, RoutingAnalysis } from '../lib/api'

interface RouteRegistrationPanelProps {
  routing: RoutingAnalysis
  drafts: RouteDraft[]
  selectedRouteIds: Set<RouteId>
  activeRouteId: RouteId | null
  onSelectRoute: (routeId: RouteId) => void
  ecrmContent: ReactNode
}

function draftFieldOrder(draft: RouteDraft | undefined): string[] {
  if (!draft) return []
  return [
    ...Object.keys(draft.fields),
    ...draft.missing_fields.filter(field => !Object.prototype.hasOwnProperty.call(draft.fields, field)),
  ]
}

function RouteDraftEditor({ route, draft }: { route: RouteRecommendation; draft?: RouteDraft }) {
  const fields = useMemo(() => draftFieldOrder(draft), [draft])
  const [fieldValues, setFieldValues] = useState<Record<string, string>>(() => draft?.fields ?? {})
  const [copyState, setCopyState] = useState<'idle' | 'success' | 'error'>('idle')

  useEffect(() => {
    setFieldValues(draft?.fields ?? {})
    setCopyState('idle')
  }, [draft])

  const missingFields = fields.filter(field => !fieldValues[field]?.trim())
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
    <section aria-labelledby="route-draft-title" style={{ marginTop: 22, padding: '22px 24px', background: '#FFFFFF', border: '1px solid #BFDBFE', borderRadius: 14 }}>
      <div style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'flex-start', gap: 14 }}>
        <div>
          <p style={{ margin: '0 0 5px', color: '#1D4ED8', fontSize: 13, fontWeight: 800 }}>선택한 경로 신고 자료</p>
          <h3 id="route-draft-title" style={{ margin: 0, color: '#0F1923', fontSize: 22, lineHeight: 1.4 }}>{route.label}</h3>
        </div>
        <button
          type="button"
          onClick={() => void copyDraft()}
          style={{ border: '1px solid #BFDBFE', background: '#EFF6FF', color: '#1D4ED8', borderRadius: 8, padding: '9px 12px', cursor: 'pointer', fontSize: 13, fontWeight: 800 }}
        >
          신고 자료 초안 복사
        </button>
      </div>
      <p style={{ margin: '11px 0 0', color: '#475569', fontSize: 14, lineHeight: 1.65 }}>
        {route.reasons[0] ?? '분석 결과와 무관하게 사용자가 직접 선택한 경로입니다. 필요한 내용을 확인해 작성할 수 있어요.'}
      </p>
      <p style={{ margin: '8px 0 16px', color: '#64748B', fontSize: 12, lineHeight: 1.55 }}>
        OCR·CaseFacts에서 확인된 값은 자동으로 채웠습니다. 원본 자료와 대조하고 빈 항목만 추가로 작성해주세요.
      </p>
      {fields.length > 0 ? (
        <div style={{ display: 'grid', gap: 13 }}>
          {fields.map(field => (
            <label key={field} style={{ display: 'grid', gap: 6 }}>
              <span style={{ color: '#334155', fontSize: 13, fontWeight: 800 }}>{field}</span>
              <textarea
                value={fieldValues[field] ?? ''}
                onChange={event => {
                  setFieldValues(current => ({ ...current, [field]: event.target.value }))
                  setCopyState('idle')
                }}
                rows={field.includes('내용') || field.includes('경위') || field.includes('상태') ? 3 : 2}
                placeholder={`${field} (확인 필요)`}
                style={{ width: '100%', boxSizing: 'border-box', padding: '10px 12px', border: '1px solid #CBD5E1', borderRadius: 8, color: '#334155', fontSize: 14, lineHeight: 1.5, resize: 'vertical', fontFamily: 'inherit' }}
              />
            </label>
          ))}
        </div>
      ) : (
        <p style={{ margin: 0, padding: '12px 14px', background: '#FFFBEB', borderRadius: 8, color: '#92400E', fontSize: 13, lineHeight: 1.55 }}>
          이 경로에 필요한 정보를 아직 확인하지 못했습니다. 공식 상담 화면에서 직접 확인해주세요.
        </p>
      )}
      {missingFields.length > 0 && (
        <p style={{ margin: '13px 0 0', color: '#9A3412', fontSize: 12, lineHeight: 1.55 }}>
          추가 확인 필요: {missingFields.join(' · ')}
        </p>
      )}
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10, alignItems: 'center', marginTop: 15 }}>
        <span style={{ color: '#64748B', fontSize: 12 }}>판단 신뢰도 {Math.round(route.confidence * 100)}%</span>
        {route.contact && <span style={{ color: '#1D4ED8', fontSize: 12, fontWeight: 800 }}>{route.contact}</span>}
        {route.official_url && <a href={route.official_url} target="_blank" rel="noreferrer" style={{ color: '#1D4ED8', fontSize: 12, fontWeight: 800 }}>공식 신고·상담 화면 열기 ↗</a>}
        <a href={route.source_url} target="_blank" rel="noreferrer" style={{ color: '#64748B', fontSize: 12 }}>근거 확인 ↗</a>
      </div>
      <p role="status" aria-live="polite" style={{ minHeight: 18, margin: '10px 0 0', color: copyState === 'error' ? '#B91C1C' : '#166534', fontSize: 12 }}>
        {copyState === 'success' && '초안을 복사했습니다. 공식 기관 화면에서 사실관계를 확인한 뒤 제출하세요.'}
        {copyState === 'error' && '복사하지 못했습니다. 내용을 직접 선택해 복사해주세요.'}
      </p>
      <p style={{ margin: '5px 0 0', color: '#64748B', fontSize: 12, lineHeight: 1.55 }}>
        이 화면은 자동 제출하지 않습니다. AI 추천은 법률 판단이 아니며, 사용자가 최종 확인해야 합니다.
      </p>
    </section>
  )
}

export default function RouteRegistrationPanel({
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
      <div style={{ marginBottom: 22, padding: '22px 24px', background: '#FFFFFF', border: '1px solid #BFDBFE', borderRadius: 14 }}>
        <p style={{ margin: '0 0 5px', color: '#1D4ED8', fontSize: 13, fontWeight: 800 }}>분석 결과와 연결된 신고 자료</p>
        <h2 id="registration-routes-title" style={{ margin: 0, color: '#0F1923', fontSize: 26, lineHeight: 1.4 }}>신고·상담 경로별로 준비하세요</h2>
        <p style={{ margin: '11px 0 0', color: '#475569', fontSize: 14, lineHeight: 1.65 }}>
          분석 결과에서 선택한 경로는 자동으로 준비 목록에 포함됩니다. 경로를 바꾸면 해당 기관에 필요한 OCR·사건 자료 초안이 표시됩니다. 현재 {selectedCount}개 경로가 선택되어 있어요.
        </p>
        <div role="tablist" aria-label="신고·상담 경로 선택" style={{ display: 'flex', flexWrap: 'wrap', gap: 8, marginTop: 16 }}>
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
                style={{ padding: '9px 11px', border: `1px solid ${active ? '#1D4ED8' : selected ? '#93C5FD' : '#CBD5E1'}`, borderRadius: 8, background: active ? '#1D4ED8' : selected ? '#EFF6FF' : '#FFFFFF', color: active ? '#FFFFFF' : '#334155', cursor: 'pointer', fontSize: 12, fontWeight: 800 }}
              >
                {route.label} · {route.applicable ? '추천' : '직접 선택'}
              </button>
            )
          })}
        </div>
        <p style={{ margin: '10px 0 0', color: '#64748B', fontSize: 12, lineHeight: 1.55 }}>
          추천되지 않은 경로도 직접 선택할 수 있습니다. 기관별 제출 전에는 원본과 자동 입력값을 반드시 대조하세요.
        </p>
      </div>

      {activeRoute?.route_id === 'ECRM' ? ecrmContent : activeRoute ? <RouteDraftEditor route={activeRoute} draft={draftByRoute.get(activeRoute.route_id)} /> : (
        <div style={{ padding: '22px 24px', background: '#FFFBEB', border: '1px solid #FDE68A', borderRadius: 14, color: '#92400E', fontSize: 14, lineHeight: 1.65 }}>
          위에서 준비할 신고·상담 경로를 선택해주세요.
        </div>
      )}
    </section>
  )
}
