import assert from 'node:assert/strict'
import test from 'node:test'

import { getFallbackQuestionBranches } from '../lib/question-flow.ts'
import { createInitialIntake, getInitialChannels, getInitialUploadStep } from '../lib/intake-flow.ts'

test('피해 신고 흐름도 연락·거래 경로 선택부터 시작한다', () => {
  assert.deepEqual(getInitialChannels('victimized'), [])
  assert.equal(getInitialUploadStep('victimized', []), 'channels')
})

test('피해 신고 시작 버튼은 경로가 비어 있는 intake를 만든다', () => {
  assert.deepEqual(createInitialIntake('victimized'), {
    channels: [],
    additionalInfo: {},
    hasAttachment: false,
    attachmentCount: 0,
    files: [],
    externalLookupConsent: false,
    ocrText: '',
  })
})

test('경로가 선택된 피해 신고 흐름은 자료 입력 단계로 진행한다', () => {
  assert.equal(getInitialUploadStep('victimized', ['social_trade']), 'materials')
})

test('문자 채널만으로 디지털 행동 질문을 열지 않는다', () => {
  const branches = getFallbackQuestionBranches({
    channels: ['message'],
    additionalInfo: {},
    ocrText: '',
    answers: {},
  })

  assert.equal(branches.digitalAction, false)
  assert.equal(branches.callerClaim, true)
})

test('URL 입력이나 OCR 링크 단서가 있을 때만 디지털 행동 질문을 연다', () => {
  const withUrl = getFallbackQuestionBranches({
    channels: ['message'],
    additionalInfo: { url: 'https://example.com' },
    ocrText: '',
    answers: {},
  })
  const withOcrLink = getFallbackQuestionBranches({
    channels: ['email'],
    additionalInfo: {},
    ocrText: '배송 조회 링크를 확인하세요.',
    answers: {},
  })

  assert.equal(withUrl.digitalAction, true)
  assert.equal(withOcrLink.digitalAction, true)
})

test('앱 채널은 앱 질문만 열고 디지털 질문을 중복해서 열지 않는다', () => {
  const branches = getFallbackQuestionBranches({
    channels: ['app'],
    additionalInfo: {},
    ocrText: '',
    answers: {},
  })

  assert.equal(branches.appAction, true)
  assert.equal(branches.digitalAction, false)
})

test('웹·QR 채널은 디지털 질문만 열고 상대방 신분을 묻지 않는다', () => {
  const branches = getFallbackQuestionBranches({
    channels: ['web_qr'],
    additionalInfo: {},
    ocrText: '',
    answers: {},
  })

  assert.equal(branches.digitalAction, true)
  assert.equal(branches.callerClaim, false)
})

for (const requestedAction of ['app_install_request', 'remote_control_request']) {
  test(`${requestedAction} 답변이 있으면 선택 채널과 무관하게 앱 질문을 연다`, () => {
    const branches = getFallbackQuestionBranches({
      channels: ['phone'],
      additionalInfo: {},
      ocrText: '',
      answers: { requested_action: [requestedAction] },
    })

    assert.equal(branches.appAction, true)
  })
}
