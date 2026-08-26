export type PlannerSituation = 'suspicious' | 'victimized'
export type PlannerChannel = 'message' | 'phone' | 'email' | 'web_qr' | 'app' | 'social_trade' | 'other'
export type PlannerAnswers = Record<string, string | string[]>


function valuesFor(answers: PlannerAnswers, key: string): string[] {
  const value = answers[key]
  return Array.isArray(value) ? value : value ? [value] : []
}

function includesAny(answers: PlannerAnswers, key: string, expected: string[]): boolean {
  return valuesFor(answers, key).some(value => expected.includes(value))
}

function hasMeaningfulSelection(answers: PlannerAnswers, key: string): boolean {
  return valuesFor(answers, key).some(value => (
    !['none', 'unknown', 'no_payment', 'not_installed'].includes(value)
  ))
}

export function getAdaptiveQuestionIds(
  situation: PlannerSituation,
  channels: PlannerChannel[],
  answers: PlannerAnswers,
): string[] {
  const questionIds = ['financial_loss', 'exposed_info', 'requested_action']
  const hasDigitalChannel = channels.some(channel => ['message', 'email', 'web_qr'].includes(channel))
  const hasContactChannel = channels.some(channel => channel !== 'other')

  if (situation === 'suspicious') {
    if (hasDigitalChannel) questionIds.push('digital_action')
    if (hasContactChannel) questionIds.push('caller_claim')
    if (channels.includes('app')) questionIds.push('app_action')
    if (channels.includes('social_trade')) questionIds.push('trade_status')
  }

  const hasFinancialLoss = includesAny(answers, 'financial_loss', ['transfer', 'payment', 'cash_or_asset'])
  const hasSensitiveExposure = includesAny(answers, 'exposed_info', [
    'identity_document',
    'card_details',
    'account_number',
    'credentials',
    'verification_code',
  ])
  const hasRiskyDigitalAction = includesAny(answers, 'digital_action', [
    'link_clicked',
    'qr_scanned',
    'attachment_opened',
    'app_downloaded',
  ]) || includesAny(answers, 'app_action', ['installed', 'permission_allowed', 'remote_control'])
  const hasRiskyRequest = hasMeaningfulSelection(answers, 'requested_action')

  if (situation === 'victimized' && includesAny(answers, 'requested_action', ['app_or_remote'])) {
    questionIds.push('app_action')
  }
  if (hasFinancialLoss) questionIds.push('transaction_timing')
  if (hasSensitiveExposure) questionIds.push('info_delivery')
  if (hasRiskyDigitalAction) questionIds.push('device_status')
  if (hasFinancialLoss || hasRiskyRequest) questionIds.push('additional_demand')

  return questionIds
}
