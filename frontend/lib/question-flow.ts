export type QuestionFlowAnswer = string | string[]

export interface FallbackQuestionInput {
  channels: string[]
  additionalInfo: Record<string, string>
  ocrText: string
  answers: Record<string, QuestionFlowAnswer>
}

export interface FallbackQuestionBranches {
  digitalAction: boolean
  callerClaim: boolean
  appAction: boolean
  tradeStatus: boolean
}

function answerValues(
  answers: Record<string, QuestionFlowAnswer>,
  key: string,
): string[] {
  const value = answers[key]
  return Array.isArray(value) ? value : value ? [value] : []
}

export function getFallbackQuestionBranches(
  input: FallbackQuestionInput,
): FallbackQuestionBranches {
  const sourceText = [
    ...Object.values(input.additionalInfo),
    input.ocrText,
  ].join('\n').toLocaleLowerCase('ko-KR')
  const hasExplicitUrl = Boolean(input.additionalInfo.url?.trim())
  const hasDigitalEvidence = hasExplicitUrl
    || input.channels.includes('web_qr')
    || [
      'http://',
      'https://',
      'www.',
      '링크',
      'url',
      'qr코드',
      'qr code',
      '큐알',
      '첨부파일',
      '첨부 파일',
      '.apk',
      '.zip',
      '파일을 열',
      '파일을 내려',
    ].some(term => sourceText.includes(term))
  const hasAppEvidence = input.channels.includes('app')
    || Boolean(input.additionalInfo.app_name?.trim())
    || answerValues(input.answers, 'requested_action').some(value => [
      'app_or_remote',
      'app_install_request',
      'remote_control_request',
    ].includes(value))
    || answerValues(input.answers, 'digital_action').includes('app_downloaded')
    || ['앱 설치', '앱을 설치', '원격제어', '원격 제어', '원격지원', '화면공유']
      .some(term => sourceText.includes(term))

  return {
    digitalAction: hasDigitalEvidence,
    callerClaim: input.channels.some(channel => ['message', 'phone', 'email', 'social_trade'].includes(channel)),
    appAction: hasAppEvidence,
    tradeStatus: input.channels.includes('social_trade'),
  }
}
