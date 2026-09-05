import assert from 'node:assert/strict'
import test from 'node:test'

import { recommendEcrmCrimeType } from '../lib/ecrm-crime-type.ts'

test('중고거래 피해는 직거래사기로 추천한다', () => {
  const result = recommendEcrmCrimeType('중고거래 앱에서 판매자에게 송금했지만 물건을 받지 못했다')
  assert.equal(result.detailType, '직거래사기')
  assert.deepEqual(result.matchedDetailTypes, ['직거래사기'])
})

test('쇼핑몰 미배송은 쇼핑몰사기로 추천한다', () => {
  assert.equal(recommendEcrmCrimeType('온라인 쇼핑몰에서 주문하고 결제했지만 배송되지 않았다').detailType, '쇼핑몰사기')
})

test('근거가 약하면 유형을 확정하지 않는다', () => {
  const result = recommendEcrmCrimeType('전화가 한 번 왔다')
  assert.equal(result.detailType, null)
  assert.deepEqual(result.matchedDetailTypes, [])
})

test('복합 사건은 단일 유형으로 단정하지 않는다', () => {
  const result = recommendEcrmCrimeType('연애하던 사람이 투자 수익을 보장한다며 송금을 요구했다')
  assert.equal(result.detailType, null)
  assert.deepEqual(result.matchedDetailTypes, ['로맨스스캠', '사이버 투자 사기'])
})

test('랜섬웨어를 일반 악성프로그램으로 바꾸지 않는다', () => {
  assert.equal(recommendEcrmCrimeType('랜섬웨어로 파일이 암호화되어 복구 비용을 요구했다').detailType, '랜섬웨어')
})
