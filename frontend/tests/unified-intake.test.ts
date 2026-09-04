import assert from 'node:assert/strict'
import test from 'node:test'
import * as intakeFlow from '../lib/intake-flow.ts'

const scenarios: Array<[string, Record<string, string | string[]>, string]> = [
  ['답변 전에는 피해를 가정하지 않는다', {}, 'suspicious'],
  ['피해 없음과 모름은 피해로 분류하지 않는다', { financial_loss: 'unknown', exposed_info: ['none'] }, 'suspicious'],
  ['뒤 질문에서 확인한 대금 지급도 피해 대응으로 연결한다', { financial_loss: 'unknown', trade_status: ['payment_sent', 'delivery_missing'] }, 'victimized'],
  ['플랫폼 밖 결제를 요구받기만 했으면 피해를 가정하지 않는다', { trade_status: ['seller_off_platform'] }, 'suspicious'],
  ['송금 답변은 피해 대응으로 연결한다', { financial_loss: 'transfer' }, 'victimized'],
  ['카드 결제 답변은 피해 대응으로 연결한다', { financial_loss: 'payment' }, 'victimized'],
  ['현금 전달도 피해 대응으로 연결한다', { financial_loss: ['cash_delivered'] }, 'victimized'],
  ['상품권 전달도 피해 대응으로 연결한다', { financial_loss: ['voucher_sent'] }, 'victimized'],
  ['가상자산 전송도 피해 대응으로 연결한다', { financial_loss: ['crypto_transferred'] }, 'victimized'],
  ['민감 정보 전달은 금전 손실이 없어도 피해 대응으로 연결한다', { financial_loss: 'none', exposed_info: ['credentials'] }, 'victimized'],
  ['원격 제어 허용은 피해 대응으로 연결한다', { app_action: ['remote_control'] }, 'victimized'],
  ['요구받았다는 답변만으로 피해를 가정하지 않는다', { requested_action: ['transfer_or_withdrawal', 'app_or_remote'] }, 'suspicious'],
  ['링크 클릭과 기본 연락처 공개만으로 피해를 가정하지 않는다', { digital_action: ['link_clicked'], exposed_info: ['contact_basic', 'account_number'] }, 'suspicious'],
]

for (const [name, answers, expected] of scenarios) {
  test(name, () => {
    assert.equal(typeof intakeFlow.getSituationFromAnswers, 'function')
    assert.equal(intakeFlow.getSituationFromAnswers(answers), expected)
  })
}

test('피해 답변을 수정하면 이전 피해 분류가 남지 않는다', () => {
  assert.equal(typeof intakeFlow.getSituationFromAnswers, 'function')
  const answers = { financial_loss: 'transfer' }
  assert.equal(intakeFlow.getSituationFromAnswers(answers), 'victimized')
  answers.financial_loss = 'none'
  assert.equal(intakeFlow.getSituationFromAnswers(answers), 'suspicious')
})
