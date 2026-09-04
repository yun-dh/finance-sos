import type { ActionContact, AnalysisAction, RouteId } from './api.ts'

export interface ActionGroups {
  primary: AnalysisAction | null
  followUp: AnalysisAction[]
  check: AnalysisAction[]
}

export function getPrimaryAction(actions: AnalysisAction[]): AnalysisAction | null {
  return actions[0] ?? null
}

export function groupActionsByPriority(actions: AnalysisAction[]): ActionGroups {
  return {
    primary: getPrimaryAction(actions),
    followUp: actions.slice(1).filter(action => action.priority !== 'check'),
    check: actions.slice(1).filter(action => action.priority === 'check'),
  }
}

export function getDisplayedActionNumbers(actions: AnalysisAction[]): Map<string, number> {
  const groups = groupActionsByPriority(actions)
  const displayedActions = [
    ...(groups.primary ? [groups.primary] : []),
    ...groups.followUp,
    ...groups.check,
  ]

  return new Map(
    displayedActions.map((action, index) => [action.action_id, index + 1]),
  )
}

const ACTION_CONTACT_ROUTE_MAP: Partial<Record<string, RouteId>> = {
  transaction_financial_company: 'FINANCIAL_PAYMENT_STOP',
  integrated_1394: 'VOICE_PHISHING_1394',
  ecrm: 'ECRM',
  kisa_118: 'KISA_SECURITY',
}

export function getRecommendedActionContacts(actions: AnalysisAction[]): ActionContact[] {
  const seen = new Set<string>()
  return actions.flatMap(action => action.contacts ?? []).filter(contact => {
    if (seen.has(contact.contact_id)) return false
    seen.add(contact.contact_id)
    return true
  })
}

export function getRecommendedRouteIds(actions: AnalysisAction[]): RouteId[] {
  return getRecommendedActionContacts(actions)
    .map(contact => ACTION_CONTACT_ROUTE_MAP[contact.contact_id])
    .filter((routeId): routeId is RouteId => Boolean(routeId))
}

export function getContactHref(contact: ActionContact): string | null {
  if (!contact.href) return null
  if (contact.kind === 'phone') {
    return /^tel:\d{3,4}$/.test(contact.href) ? contact.href : null
  }
  if (contact.kind === 'web') {
    return contact.href.startsWith('https://') ? contact.href : null
  }
  return null
}

export const ANALYSIS_FAILURE_GUIDANCE = {
  verifiedAt: '2026-08-30',
  steps: [
    '상대방과의 추가 연락·송금·정보 입력을 중단하세요.',
    '이미 금전 피해가 있다면 거래 금융회사 또는 112에 즉시 연락하세요.',
    '원격제어·악성 앱이 의심되면 해당 기기의 네트워크를 끄고 안전한 다른 기기에서 118에 상담하세요.',
  ],
  contacts: [
    { label: '경찰 긴급신고', href: 'tel:112' },
    { label: 'KISA 인터넷 침해 상담', href: 'tel:118' },
  ],
} as const
