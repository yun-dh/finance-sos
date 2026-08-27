export type IntakeSituation = 'suspicious' | 'victimized'
export type IntakeStep = 'channels' | 'materials'

export function getInitialChannels(_situation: IntakeSituation): string[] {
  return []
}

export function getInitialUploadStep(
  _situation: IntakeSituation,
  channels: string[],
): IntakeStep {
  return channels.length > 0 ? 'materials' : 'channels'
}
