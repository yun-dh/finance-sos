import assert from 'node:assert/strict'
import test from 'node:test'

import { deriveRiskLevel, pruneHiddenAnswers } from '../lib/analysis-rules.ts'

test('online trade fallback risk matches the backend safety mapping', () => {
  assert.equal(deriveRiskLevel('suspicious', { trade_status: ['seller_off_platform'] }), 'caution')
  assert.equal(deriveRiskLevel('suspicious', { trade_status: ['payment_sent'] }), 'urgent')
  assert.equal(deriveRiskLevel('suspicious', { trade_status: ['delivery_missing'] }), 'urgent')
  assert.equal(deriveRiskLevel('suspicious', { trade_status: ['seller_disappeared'] }), 'urgent')
})

test('answers for conditional questions are removed when the questions disappear', () => {
  const answers = {
    financial_loss: 'none',
    exposed_info: ['none'],
    requested_action: ['none'],
    transaction_timing: 'today',
    info_delivery: 'photo_sent',
  }

  assert.deepEqual(
    pruneHiddenAnswers(answers, ['financial_loss', 'exposed_info', 'requested_action']),
    {
      financial_loss: 'none',
      exposed_info: ['none'],
      requested_action: ['none'],
    },
  )
})
