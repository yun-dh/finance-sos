import assert from 'node:assert/strict'
import test from 'node:test'

import { recommendEcrmCrimeType } from '../lib/ecrm-crime-type.ts'

test('중고거래 피해는 직거래 사기로 추천한다', () => {
  const result = recommendEcrmCrimeType('중고거래 앱에서 판매자에게 송금했지만 물건을 받지 못했다')
  assert.equal(result.detailType, '직거래사기')
})

test('쇼핑몰 미배송은 쇼핑몰 사기로 추천한다', () => {
  const result = recommendEcrmCrimeType('온라인 쇼핑몰에서 주문하고 결제했지만 배송되지 않았다')
  assert.equal(result.detailType, '쇼핑몰사기')
})

test('근거가 약하면 유형을 확정하지 않는다', () => {
  const result = recommendEcrmCrimeType('전화가 한 번 왔다')
  assert.equal(result.detailType, null)
})

test('로맨스스캠은 관계 형성과 돈 요구가 함께 있을 때 추천한다', () => {
  assert.equal(recommendEcrmCrimeType('데이트앱에서 연애하던 사람이 병원비 송금을 요구했다').detailType, '로맨스스캠')
  assert.equal(recommendEcrmCrimeType('데이트앱에서 연애를 시작했다').detailType, null)
})
test('복합 사건은 단일 유형으로 단정하지 않는다', () => {
  assert.equal(recommendEcrmCrimeType('연애하던 사람이 투자 수익을 보장한다며 송금을 요구했다').detailType, null)
})
test('랜섬웨어를 일반 악성프로그램으로 바꾸지 않는다', () => {
  assert.equal(recommendEcrmCrimeType('랜섬웨어로 파일이 암호화되어 복구 비용을 요구했다').detailType, '랜섬웨어')
})
