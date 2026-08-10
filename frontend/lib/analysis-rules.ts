export type SituationType = 'suspicious' | 'victimized'
export type AnalysisAnswer = string | string[]
export type AnalysisAnswers = Record<string, AnalysisAnswer>

export function answerValues(answers: AnalysisAnswers, key: string): string[] {
  const value = answers[key]
  return Array.isArray(value) ? value : value ? [value] : []
}

export function hasAnswer(
  answers: AnalysisAnswers,
  key: string,
  ...expected: string[]
): boolean {
  return answerValues(answers, key).some(value => expected.includes(value))
}

export function hasMeaningfulSelection(answers: AnalysisAnswers, key: string): boolean {
  return answerValues(answers, key).some(
    value => !['none', 'unknown', 'no_payment', 'not_installed'].includes(value),
  )
}

export function hasSensitiveInfoExposure(answers: AnalysisAnswers): boolean {
  return hasAnswer(
    answers,
    'exposed_info',
    'identity_document',
    'card_details',
    'account_number',
    'credentials',
    'verification_code',
  )
}

export function hasDeviceCompromise(answers: AnalysisAnswers): boolean {
  return hasAnswer(
    answers,
    'app_action',
    'permission_allowed',
    'remote_control',
    'security_app_deleted',
  ) || hasAnswer(
    answers,
    'device_status',
    'app_still_present',
    'phone_abnormal',
  )
}

export function deriveRiskLevel(
  situation: SituationType,
  answers: AnalysisAnswers,
): 'urgent' | 'caution' | 'unclear' {
  const hasFinancialLoss = hasAnswer(
    answers,
    'financial_loss',
    'transfer',
    'payment',
    'cash_or_asset',
  )
  const hasSensitiveExposure = hasSensitiveInfoExposure(answers)
  const hasRiskyDigitalAction = hasAnswer(
    answers,
    'digital_action',
    'link_clicked',
    'qr_scanned',
    'attachment_opened',
    'app_downloaded',
  ) || hasAnswer(answers, 'app_action', 'installed', 'permission_allowed', 'remote_control')
  const hasRiskyRequest = hasMeaningfulSelection(answers, 'requested_action')
  const hasVictimizedDeviceCompromise = hasDeviceCompromise(answers)
  const hasLegacyVictim = answers.transfer === '네, 보냈어요'
    || answers.personal_info === '네, 입력했어요'
  const hasLegacySuspicion = answers.link === '네, 했어요'
    || answers.personal_info === '네, 요구했어요'
    || answers.impersonation === '네, 그런 것 같아요'
  const hasUrgentTradeStatus = hasAnswer(
    answers,
    'trade_status',
    'payment_sent',
    'delivery_missing',
    'seller_disappeared',
  )
  const hasCautionTradeStatus = hasAnswer(answers, 'trade_status', 'seller_off_platform')

  if (
    hasFinancialLoss
    || hasSensitiveExposure
    || hasUrgentTradeStatus
    || (situation === 'victimized' && (hasVictimizedDeviceCompromise || hasLegacyVictim))
  ) return 'urgent'
  if (
    hasCautionTradeStatus
    || [hasRiskyDigitalAction, hasRiskyRequest, hasLegacySuspicion].filter(Boolean).length >= 2
  ) return 'caution'
  return 'unclear'
}

export function pruneHiddenAnswers(
  answers: AnalysisAnswers,
  visibleQuestionIds: string[],
): AnalysisAnswers {
  const visible = new Set(visibleQuestionIds)
  return Object.fromEntries(
    Object.entries(answers).filter(([questionId]) => visible.has(questionId)),
  )
}
