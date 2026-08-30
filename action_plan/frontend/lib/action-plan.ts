import type { ActionContact, AnalysisAction } from './api.ts'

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
