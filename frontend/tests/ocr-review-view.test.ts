import assert from 'node:assert/strict'
import test from 'node:test'
import { buildOCRReviewView } from '../lib/ocr-review-view.ts'

test('구조화 OCR은 원문 대신 핵심 정보와 내용 정리만 검토 화면에 제공한다', () => {
  const view = buildOCRReviewView({
    summary: '판매자의 송금 요청과 계좌 정보가 확인됐어요.',
    facts: [
      { kind: 'phone', label: '전화번호', value: '010-1234-5678', needs_review: false },
      { kind: 'account', label: '계좌번호', value: '123-456-789012', needs_review: true },
    ],
    sections: [{ title: '대화·거래 내용', text: '판매자가 개인 계좌로 송금을 요청했습니다.' }],
    needs_review: ['계좌번호는 원본 이미지와 대조해주세요.'],
    discarded_count: 4,
  }, '홈\n메뉴\n판매자에게 송금\n확인')

  assert.equal(view.summary, '판매자의 송금 요청과 계좌 정보가 확인됐어요.')
  assert.deepEqual(view.facts.map(fact => fact.value), ['010-1234-5678', '123-456-789012'])
  assert.deepEqual(view.sections, [{ title: '대화·거래 내용', text: '판매자가 개인 계좌로 송금을 요청했습니다.' }])
  assert.deepEqual(view.needsReview, ['계좌번호는 원본 이미지와 대조해주세요.'])
  assert.equal(view.editableText, '판매자가 개인 계좌로 송금을 요청했습니다.')
})
