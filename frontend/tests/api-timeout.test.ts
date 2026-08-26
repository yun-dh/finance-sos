import assert from 'node:assert/strict'
import test from 'node:test'

import {
  ANALYSIS_TIMEOUT_MS,
  ATTACHMENT_ANALYSIS_TIMEOUT_MS,
  createAnalysisTimeout,
  requestAnalysis,
} from '../lib/api.ts'


test('분석 요청 타임아웃은 15초 뒤 AbortSignal을 중단한다', () => {
  let scheduledDelay = 0
  let scheduledCallback: (() => void) | undefined
  let cancelled = false

  const timeout = createAnalysisTimeout(
    ((callback: () => void, delay?: number) => {
      scheduledCallback = callback
      scheduledDelay = delay ?? 0
      return 7
    }) as typeof globalThis.setTimeout,
    ((id: number) => {
      assert.equal(id, 7)
      cancelled = true
    }) as typeof globalThis.clearTimeout,
  )

  assert.equal(scheduledDelay, ANALYSIS_TIMEOUT_MS)
  assert.equal(timeout.signal.aborted, false)
  scheduledCallback?.()
  assert.equal(timeout.signal.aborted, true)
  timeout.cancel()
  assert.equal(cancelled, true)
})


test('첨부 OCR 분석은 초기 모델 준비 시간을 고려해 45초를 허용한다', () => {
  let scheduledDelay = 0
  const timeout = createAnalysisTimeout(
    ((callback: () => void, delay?: number) => {
      void callback
      scheduledDelay = delay ?? 0
      return 9
    }) as typeof globalThis.setTimeout,
    (() => undefined) as typeof globalThis.clearTimeout,
    ATTACHMENT_ANALYSIS_TIMEOUT_MS,
  )

  assert.equal(scheduledDelay, 45_000)
  assert.equal(timeout.signal.aborted, false)
  timeout.cancel()
})


test('JSON과 multipart 분석 요청 모두 timeout signal을 전달한다', async () => {
  const originalFetch = globalThis.fetch
  const calls: Array<{ url: string; init?: RequestInit }> = []
  globalThis.fetch = (async (input: string | URL | Request, init?: RequestInit) => {
    calls.push({ url: String(input), init })
    return new Response(JSON.stringify({
      risk_level: 'unclear',
      summary: 'test',
      signals: [],
      similar_cases: [],
      actions: [],
      disclaimer: 'test',
    }), { status: 200, headers: { 'Content-Type': 'application/json' } })
  }) as typeof globalThis.fetch

  try {
    const baseIntake = {
      channels: ['message'],
      additionalInfo: { url: 'https://example.com' },
      hasAttachment: false,
      attachmentCount: 0,
      files: [],
    }
    await requestAnalysis('suspicious', {}, baseIntake)
    await requestAnalysis('suspicious', {}, {
      ...baseIntake,
      hasAttachment: true,
      attachmentCount: 1,
      files: [new File(['image'], 'evidence.png', { type: 'image/png' })],
    })
    await requestAnalysis('victimized', {}, baseIntake)
  } finally {
    globalThis.fetch = originalFetch
  }

  assert.equal(calls.length, 3)
  assert.match(calls[0].url, /\/api\/analyze$/)
  assert.match(calls[1].url, /\/api\/analyze-with-attachments$/)
  assert.ok(calls.every(call => call.init?.signal instanceof AbortSignal))
  assert.equal(JSON.parse(String(calls[0].init?.body)).perform_external_checks, true)
  assert.ok(calls[1].init?.body instanceof FormData)
  assert.equal(JSON.parse(String(calls[2].init?.body)).perform_external_checks, true)
})
