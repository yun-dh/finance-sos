import type { ExternalLookup, ExternalPhoneStatus, ExternalURLStatus } from './api'

export const ANALYSIS_MIN_DURATION_MS = 3_600

export type AnalysisResultState = 'ready' | 'error'
export type SimilarCaseDisplayState = 'empty' | 'results'

export function getAnalysisResultState(analysisFailed: boolean): AnalysisResultState {
  return analysisFailed ? 'error' : 'ready'
}

export function getSimilarCaseDisplayState(caseCount: number): SimilarCaseDisplayState {
  return caseCount > 0 ? 'results' : 'empty'
}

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
    // Even without a URL/phone/attachment, consent enables the optional
    // official-institution case-search fallback when the local catalog misses.
    required: true,
  }
}

export type ExternalLookupStatus = ExternalURLStatus | ExternalPhoneStatus
export type ExternalLookupViewState = 'hidden' | 'failed' | 'no_targets' | 'results'

export function getExternalLookupViewState({
  requested,
  analysisFailed,
  lookup,
}: {
  requested: boolean
  analysisFailed: boolean
  lookup?: ExternalLookup
}): ExternalLookupViewState {
  if (!requested) return 'hidden'
  if (analysisFailed || !lookup || !lookup.consented) return 'failed'
  if (lookup.urls.length === 0 && lookup.phones.length === 0) return 'no_targets'
  return 'results'
}

export function getExternalLookupViewMessage(
  state: ExternalLookupViewState,
): { title: string; description: string } | null {
  if (state === 'no_targets') {
    return {
      title: '조회 가능한 URL이나 전화번호를 찾지 못했어요',
      description: '직접 입력한 값이나 이미지에서 조회 가능한 형식을 확인하지 못했어요. 입력값을 확인한 뒤 다시 시도해주세요.',
    }
  }
  if (state === 'failed') {
    return {
      title: '외부 조회를 완료하지 못했어요',
      description: '입력한 URL이나 전화번호를 외부 서비스에서 확인하지 못했어요. 잠시 후 다시 시도해주세요.',
    }
  }
  return null
}

export function getExternalLookupStatusLabel(
  status: ExternalLookupStatus,
  verificationMethod?: 'local_registry' | 'naver_official_domain' | null,
): string {
  switch (status) {
    case 'official_match':
      return verificationMethod === 'naver_official_domain'
        ? 'NAVER 검색에서 공식 도메인을 확인했어요'
        : '공식 대표번호와 일치해요'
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
