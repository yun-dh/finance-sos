export type IntakeSituation = 'suspicious' | 'victimized'
export type IntakeStep = 'channels' | 'materials'

export function getInitialChannels<T extends string = string>(_situation: IntakeSituation): T[] {
  return []
}

export function createInitialIntake<T extends string = string>(situation: IntakeSituation) {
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
