import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

import { requestReportDraft } from '../lib/api.ts'


const panelSource = readFileSync(
  new URL('../components/RegistrationPanel.tsx', import.meta.url),
  'utf8',
)

test('이체 OCR 결과는 사용자가 후보를 선택한 뒤에만 폼에 반영한다', () => {
  assert.match(panelSource, /사용할 이체 내역을 선택해주세요/)
  assert.match(panelSource, /onClick=\{\(\) => applyTransferCandidate\(candidate\)\}/)
  assert.match(panelSource, /이 내역을 신고 폼에 반영/)
  assert.match(panelSource, /OCR 선택값/)
  assert.doesNotMatch(panelSource, /신고 이유/)
})

test('초안 생성에는 OCR 원문 전체를 설명으로 다시 넣지 않는다', () => {
  assert.doesNotMatch(panelSource, /description: \[additionalInfo\.description, analysis\?\.display_ocr_text/)
  assert.match(panelSource, /description: additionalInfo\.description/)
})

test('미확인 업체명은 네이버 검색 상태와 함께 검토 후보로 남긴다', () => {
  assert.match(panelSource, /counterparty_kind === 'unverified_business'/)
  assert.match(panelSource, /counterparty_kind === 'known_business'/)
  assert.match(panelSource, /네이버 검색에서 공식 업체로 명확히 확인되지 않아 후보에 포함/)
  assert.match(panelSource, /네이버 검색을 완료하지 못해 후보에서 제외하지 않았/)
})

test('AI 초안 요청은 선택 답변과 현재 편집 상태를 서버에 전달한다', async () => {
  const originalFetch = globalThis.fetch
  let requestBody: Record<string, unknown> = {}
  globalThis.fetch = async (_input, init) => {
    requestBody = JSON.parse(String(init?.body)) as Record<string, unknown>
    return new Response(JSON.stringify({
      sections: {
        damage_details: '계좌이체를 했습니다.',
        incident_narrative: '',
        current_situation: '',
      },
      generation_mode: 'ai',
      notice: '확인된 사실 항목만 정리했습니다.',
    }), { status: 200, headers: { 'Content-Type': 'application/json' } })
  }

  try {
    const result = await requestReportDraft({
      situation: 'victimized',
      channels: ['social_trade'],
      answers: { financial_loss: 'transfer' },
      answerNotes: { financial_loss: '판매자에게 송금했습니다.' },
      additionalInfo: { description: '중고거래 앱에서 연락했습니다.' },
      facts: {
        phone: '',
        email: '',
        account: '110-123-456789',
        bank: '신한은행',
        amount: '500,000원',
        occurred_at: '2026-08-13T17:13',
        service_or_place: '중고거래 앱',
        counterparty_identity: '김철수',
        damage_details: '',
        incident_narrative: '',
        current_situation: '',
        evidence_materials: [],
      },
    })

    assert.equal(result?.generation_mode, 'ai')
    assert.deepEqual(requestBody.answers, { financial_loss: 'transfer' })
    assert.deepEqual(requestBody.answer_notes, { financial_loss: '판매자에게 송금했습니다.' })
    assert.deepEqual((requestBody.facts as Record<string, unknown>).account, '110-123-456789')
  } finally {
    globalThis.fetch = originalFetch
  }
})

test('AI 요청 실패 시 null을 반환해 수동 입력 fallback을 유지한다', async () => {
  const originalFetch = globalThis.fetch
  globalThis.fetch = async () => { throw new Error('network error') }
  try {
    const result = await requestReportDraft({
      situation: 'victimized',
      channels: [],
      answers: {},
      facts: {
        phone: '', email: '', account: '', bank: '', amount: '', occurred_at: '',
        service_or_place: '', counterparty_identity: '', damage_details: '',
        incident_narrative: '', current_situation: '', evidence_materials: [],
      },
    })
    assert.equal(result, null)
  } finally {
    globalThis.fetch = originalFetch
  }
})
