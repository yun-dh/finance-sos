import assert from 'node:assert/strict'
import test from 'node:test'
import { getReportPreparationOptions, recommendPrimaryRouteId, recommendReportPreparationType } from '../lib/report-preparation.ts'
import type { AnalysisResult, RouteDraft, RouteId, RouteRecommendation } from '../lib/api.ts'

const visibleRouteIds: RouteId[] = [
  'ECRM',
  'KISA_PRIVACY',
  'KISA_SECURITY',
  'KISA_CALLER_ID_SPOOFING',
  'KISA_SPAM',
  'VOICE_PHISHING_1394',
]

function makeRoute(routeId: RouteId): RouteRecommendation {
  return {
    route_id: routeId,
    label: routeId,
    applicable: true,
    confidence: 0.8,
    urgency: 'normal',
    reasons: [],
    evidence_refs: [],
    missing_fields: [],
    recommended_actions: [],
    source_url: 'https://example.com/source',
  }
}

function makeDraft(routeId: RouteId): RouteDraft {
  return { route_id: routeId, title: routeId, fields: {}, missing_fields: [], copy_text: '' }
}

function makeAnalysis(summary: string, routeIds: RouteId[]): AnalysisResult {
  return {
    risk_level: 'caution',
    summary,
    signals: [],
    similar_cases: [],
    actions: [],
    disclaimer: '',
    routing_analysis: {
      incident_types: [],
      summary,
      routes: routeIds.map(makeRoute),
      unknown_fields: [],
      overall_confidence: 0.8,
      analysis_mode: 'rules',
    },
    route_drafts: routeIds.map(makeDraft),
  }
}

test('모든 신고 경로는 유형별 질문과 필수·추천 자료를 갖는다', () => {
  for (const routeId of visibleRouteIds) {
    const options = getReportPreparationOptions(routeId)
    assert.ok(options.length > 0)
    assert.ok(options.every(option => option.questions.length >= 3 && option.required.length >= 3 && option.recommended.length > 0))
  }
})

test('추천 신고 경로는 사건 성격에 따라 우선순위를 바꾼다', () => {
  const phishingAnalysis = makeAnalysis('기관사칭과 스미싱 의심', ['ECRM', 'VOICE_PHISHING_1394', 'KISA_SECURITY'])
  assert.equal(
    recommendPrimaryRouteId(
      phishingAnalysis,
      'suspicious',
      {},
      ['message'],
      {},
      phishingAnalysis.route_drafts ?? [],
    ),
    'VOICE_PHISHING_1394',
  )

  const victimizedAnalysis = makeAnalysis('온라인 거래 피해', ['ECRM', 'KISA_PRIVACY'])
  assert.equal(
    recommendPrimaryRouteId(
      victimizedAnalysis,
      'victimized',
      { financial_loss: ['transfer'] },
      ['social_trade'],
      {},
      victimizedAnalysis.route_drafts ?? [],
    ),
    'ECRM',
  )
})

test('공식 ECRM 세부유형 단서는 이용자용 유형 추천으로 연결한다', () => {
  const analysis = makeAnalysis('데이트앱에서 연애하던 사람이 병원비 송금을 요구했어요', ['ECRM'])
  const option = recommendReportPreparationType('ECRM', analysis, {}, ['app'], {})
  assert.equal(option.id, 'romance_scam')
})
