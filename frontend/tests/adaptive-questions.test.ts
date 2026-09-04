import assert from 'node:assert/strict'
import test from 'node:test'

import {
  requestAnalysis,
  requestNextQuestion,
  requestOCR,
  prepareIntakeForQuestions,
  type AnalysisIntake,
} from '../lib/api.ts'

const intake: AnalysisIntake = {
  channels: ['message'],
  additionalInfo: {},
  hasAttachment: true,
  attachmentCount: 1,
  files: [],
  externalLookupConsent: false,
  ocrText: '은행을 사칭한 링크가 확인됐어요.',
}

test('맞춤 질문 요청에 업로드 OCR 텍스트를 포함한다', async () => {
  const originalFetch = globalThis.fetch
  let requestBody: Record<string, unknown> | null = null
  globalThis.fetch = async (_input, init) => {
    requestBody = JSON.parse(String(init?.body)) as Record<string, unknown>
    return new Response(JSON.stringify({
      profile: {},
      next_question: null,
      triage_complete: true,
      remaining_question_count: 0,
    }), {
      status: 200,
      headers: { 'Content-Type': 'application/json' },
    })
  }

  try {
    await requestNextQuestion('suspicious', {}, intake, [])
  } finally {
    globalThis.fetch = originalFetch
  }

  const capturedBody = requestBody as unknown as Record<string, unknown>
  assert.equal(capturedBody.ocr_text, intake.ocrText)
})

test('업로드 자료가 있으면 기존 OCR API에서 마스킹 텍스트를 받아온다', async () => {
  const originalFetch = globalThis.fetch
  let requestedUrl = ''
  globalThis.fetch = async (input) => {
    requestedUrl = String(input)
    return new Response(JSON.stringify({
      documents: [{ filename: 'message.png', text: '은행을 사칭한 링크' }],
      combined_text: '은행을 사칭한 링크',
    }), {
      status: 200,
      headers: { 'Content-Type': 'application/json' },
    })
  }

  try {
    const result = await requestOCR([
      new File(['placeholder'], 'message.png', { type: 'image/png' }),
    ])
    assert.equal(result, '은행을 사칭한 링크')
  } finally {
    globalThis.fetch = originalFetch
  }

  assert.match(requestedUrl, /\/api\/ocr$/)
})

test('질문 시작 전에 OCR 결과를 intake에 붙인다', async () => {
  const originalFetch = globalThis.fetch
  globalThis.fetch = async () => new Response(JSON.stringify({
    documents: [],
    combined_text: '사칭 기관과 링크 정보',
  }), {
    status: 200,
    headers: { 'Content-Type': 'application/json' },
  })

  try {
    const prepared = await prepareIntakeForQuestions({
      ...intake,
      ocrText: '',
      files: [new File(['placeholder'], 'message.png', { type: 'image/png' })],
    })
    assert.equal(prepared.ocrText, '사칭 기관과 링크 정보')
  } finally {
    globalThis.fetch = originalFetch
  }
})

test('최종 분석 요청에도 선행 OCR 텍스트를 전달한다', async () => {
  const originalFetch = globalThis.fetch
  let requestBody: Record<string, unknown> | null = null
  globalThis.fetch = async (_input, init) => {
    requestBody = JSON.parse(String(init?.body)) as Record<string, unknown>
    return new Response('{}', { status: 200 })
  }

  try {
    await requestAnalysis('suspicious', {}, {
      ...intake,
      files: [],
    })
  } finally {
    globalThis.fetch = originalFetch
  }

  const capturedBody = requestBody as unknown as Record<string, unknown>
  assert.equal(capturedBody.ocr_text, intake.ocrText)
})

test('직접 설명 입력란은 선택지 버튼 바로 아래에 렌더링된다', async () => {
  const { readFileSync } = await import('node:fs')
  const { resolve } = await import('node:path')
  const source = readFileSync(resolve(process.cwd(), 'app/page.tsx'), 'utf8')
  const optionsStart = source.indexOf('{question.options.map(option => {')
  const optionsEnd = source.indexOf('\n          })', optionsStart)
  const optionsBlock = source.slice(optionsStart, optionsEnd)
  const buttonEnd = optionsBlock.indexOf('</button>')
  const descriptionInput = optionsBlock.indexOf('aria-label="상황 직접 설명"')

  assert.ok(optionsStart >= 0)
  assert.ok(buttonEnd >= 0)
  assert.ok(descriptionInput > buttonEnd)
  assert.equal(source.indexOf('selectedOptions.includes(\'free_description\') && (', 0), -1)
})
