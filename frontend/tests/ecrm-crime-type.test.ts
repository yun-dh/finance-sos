import assert from 'node:assert/strict'
import test from 'node:test'

import { recommendEcrmCrimeType } from '../lib/ecrm-crime-type.ts'

test('중고거래 피해는 직거래 사기로 추천한다', () => {
  const result = recommendEcrmCrimeType('중고거래 앱에서 판매자에게 송금했지만 물건을 받지 못했다')
  assert.equal(result.detailType, '직거래 사기')
})

test('쇼핑몰 미배송은 쇼핑몰 사기로 추천한다', () => {
  const result = recommendEcrmCrimeType('온라인 쇼핑몰에서 주문하고 결제했지만 배송되지 않았다')
  assert.equal(result.detailType, '쇼핑몰 사기')
})

test('근거가 약하면 유형을 확정하지 않는다', () => {
  const result = recommendEcrmCrimeType('전화가 한 번 왔다')
  assert.equal(result.detailType, null)
})
