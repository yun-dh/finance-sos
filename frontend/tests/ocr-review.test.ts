import assert from 'node:assert/strict'
import test from 'node:test'
import { requestAnalysis, prepareIntakeForQuestions, requestOCRReview } from '../lib/api.ts'

const intake = {
  channels: ['message'], additionalInfo: {}, hasAttachment: true, attachmentCount: 1,
  files: [new File(['image'], 'test.png', { type: 'image/png' })],
  externalLookupConsent: false, ocrText: '', ocrReviewed: true,
}

test('수정한 OCR은 이미지 재분석 없이 최종 분석에 전달한다', async () => {
  const original = globalThis.fetch
  const seen: Array<{ url: string; body: any }> = []
  globalThis.fetch = async (url, init) => {
    seen.push({ url: String(url), body: JSON.parse(String(init?.body)) })
    return new Response('{}')
  }
  try {
    for (const text of ['송금한 적 없음', '']) {
      await requestAnalysis('suspicious', {}, { ...intake, ocrText: text })
    }
    assert.equal(seen.length, 2)
    assert.ok(seen.every(item => item.url.endsWith('/api/analyze')))
    assert.deepEqual(seen.map(item => item.body.ocr_text), ['송금한 적 없음', ''])
  } finally { globalThis.fetch = original }
})

test('확인한 빈 OCR도 질문 전에 다시 추출하지 않는다', async () => {
  const original = globalThis.fetch
  globalThis.fetch = async () => { throw new Error('must not re-OCR') }
  try {
    assert.equal(await prepareIntakeForQuestions(intake), intake)
  } finally { globalThis.fetch = original }
})

test('업로드 검토 요청은 Luna 정리와 실패 사유를 전달한다', async () => {
  const original = globalThis.fetch
  globalThis.fetch = async (_url, init) => {
    assert.equal((init?.body as FormData).get('refine'), 'true')
    return new Response(JSON.stringify({
      combined_text: '원문', review_text: '원문', refinement_status: 'missing_key',
      refinement_message: 'AI 정리를 사용할 수 없어 원문을 표시합니다.',
    }))
  }
  try {
    const review = await requestOCRReview(intake.files)
    assert.equal(review.review_text, '원문')
    assert.equal(review.refinement_status, 'missing_key')
  } finally { globalThis.fetch = original }
})
