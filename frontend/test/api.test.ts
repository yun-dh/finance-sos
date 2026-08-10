import assert from 'node:assert/strict'
import test from 'node:test'

import {
  ANALYSIS_TIMEOUT_MS,
  fetchWithTimeout,
  requestAnalysis,
} from '../lib/api.ts'

const EMPTY_INTAKE = {
  channels: [],
  additionalInfo: {},
  hasAttachment: false,
  attachmentCount: 0,
  files: [],
}

test('analysis requests use a 15 second timeout', () => {
  assert.equal(ANALYSIS_TIMEOUT_MS, 15_000)
})

test('fetchWithTimeout aborts a stalled request', async () => {
  const originalFetch = globalThis.fetch
  globalThis.fetch = ((_input, init) => new Promise((_resolve, reject) => {
    init?.signal?.addEventListener('abort', () => {
      reject(new DOMException('timed out', 'AbortError'))
    })
  })) as typeof fetch

  try {
    await assert.rejects(
      fetchWithTimeout('https://example.test/slow', {}, 5),
      (error: unknown) => error instanceof DOMException && error.name === 'AbortError',
    )
  } finally {
    globalThis.fetch = originalFetch
  }
})

test('JSON analysis passes an abort signal and falls back after an HTTP error', async () => {
  const originalFetch = globalThis.fetch
  let requestSignal: AbortSignal | null = null
  globalThis.fetch = (async (_input, init) => {
    requestSignal = init?.signal ?? null
    return new Response('{}', { status: 503 })
  }) as typeof fetch

  try {
    const result = await requestAnalysis('victimized', {}, EMPTY_INTAKE)
    assert.equal(result, null)
    const capturedSignal = requestSignal as AbortSignal | null
    assert.ok(capturedSignal)
    assert.equal(capturedSignal.aborted, false)
  } finally {
    globalThis.fetch = originalFetch
  }
})

test('multipart analysis also passes an abort signal', async () => {
  const originalFetch = globalThis.fetch
  let requestSignal: AbortSignal | null = null
  globalThis.fetch = (async (_input, init) => {
    requestSignal = init?.signal ?? null
    return new Response('{}', { status: 503 })
  }) as typeof fetch

  try {
    const result = await requestAnalysis('victimized', {}, {
      ...EMPTY_INTAKE,
      hasAttachment: true,
      attachmentCount: 1,
      files: [new File([new Uint8Array([1])], 'evidence.png', { type: 'image/png' })],
    })
    assert.equal(result, null)
    const capturedSignal = requestSignal as AbortSignal | null
    assert.ok(capturedSignal)
    assert.equal(capturedSignal.aborted, false)
  } finally {
    globalThis.fetch = originalFetch
  }
})
