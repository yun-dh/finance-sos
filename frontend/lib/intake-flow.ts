export type IntakeSituation = 'suspicious' | 'victimized'
export type IntakeStep = 'channels' | 'materials'

export function getInitialChannels<T extends string = string>(_situation: IntakeSituation = 'suspicious'): T[] {
  return []
}

export function createInitialIntake<T extends string = string>(situation: IntakeSituation = 'suspicious') {
  return {
    channels: getInitialChannels<T>(situation),
    additionalInfo: {},
    hasAttachment: false,
    attachmentCount: 0,
    files: [],
    externalLookupConsent: false,
    ocrText: '',
  }
}

export function getInitialUploadStep(
  _situation: IntakeSituation,
  channels: string[],
): IntakeStep {
  return channels.length > 0 ? 'materials' : 'channels'
}

// Use confirmed answers to choose the existing response path, never the entry
// button, contact channel, OCR text, or an action someone only requested.
export function getSituationFromAnswers(
  answers: Record<string, string | string[]>,
): IntakeSituation {
  const confirmedActions: Record<string, readonly string[]> = {
    financial_loss: [
      'transfer',
      'payment',
      'cash_or_asset',
      'cash_delivered',
      'voucher_sent',
      'crypto_transferred',
    ],
    trade_status: ['payment_sent'],
    exposed_info: ['identity_document', 'card_details', 'credentials', 'verification_code'],
    app_action: ['permission_allowed', 'remote_control', 'security_app_deleted'],
    device_status: ['app_still_present', 'phone_abnormal'],
  }
  const needsDamageResponse = Object.entries(confirmedActions).some(([key, expected]) => {
    const answer = answers[key]
    const values = Array.isArray(answer) ? answer : answer ? [answer] : []
    return values.some(value => expected.includes(value))
  })
  return needsDamageResponse ? 'victimized' : 'suspicious'
}
