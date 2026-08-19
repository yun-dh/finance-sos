import type { ExternalPhoneStatus, ExternalURLStatus } from './api'

export const ANALYSIS_MIN_DURATION_MS = 3_600

export function getRemainingAnalysisDelay(
  startedAt: number,
  completedAt: number,
  minimumDuration = ANALYSIS_MIN_DURATION_MS,
): number {
  return Math.max(0, minimumDuration - Math.max(0, completedAt - startedAt))
}

interface ExternalLookupInput {
  additionalInfo: Record<string, string>
  hasAttachment: boolean
}

export interface ExternalLookupTargets {
  hasUrl: boolean
  hasPhone: boolean
  hasAttachment: boolean
  required: boolean
}

export function getExternalLookupTargets({
  additionalInfo,
  hasAttachment,
}: ExternalLookupInput): ExternalLookupTargets {
  const hasUrl = Boolean(additionalInfo.url?.trim())
  const hasPhone = Boolean(additionalInfo.phone?.trim())

  return {
    hasUrl,
    hasPhone,
    hasAttachment,
    required: hasUrl || hasPhone || hasAttachment,
  }
}

export type ExternalLookupStatus = ExternalURLStatus | ExternalPhoneStatus

export function getExternalLookupStatusLabel(status: ExternalLookupStatus): string {
  switch (status) {
    case 'detected':
      return '위험 URL이 확인됐어요'
    case 'not_detected':
      return '알려진 위험 목록에서 발견되지 않았어요'
    case 'mentions_found':
      return '공개 검색 정황이 발견됐어요'
    case 'no_public_mentions':
      return '공개 검색에서 관련 문서를 찾지 못했어요'
    case 'unavailable':
      return '외부 조회를 완료하지 못했어요'
  }
}
