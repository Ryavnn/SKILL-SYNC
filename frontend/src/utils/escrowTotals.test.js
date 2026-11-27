import test from 'node:test'
import assert from 'node:assert/strict'
import { escrowTotals } from './escrowTotals.js'

test('full deposit less milestone releases and refunds regardless of history order', () => {
  const rows = [
    { type: 'release', amount: '300.25', status: 'completed', payment_mode: 'paper', created_at: '2026-11-27' },
    { type: 'refund', amount: '100.10', status: 'completed', payment_mode: 'paper' },
    { type: 'deposit', amount: '1000.00', status: 'completed', payment_mode: 'paper' },
  ]
  const expected = { spent: 300.25, escrow: 599.65, releasedMonth: 300.25, mode: 'paper' }
  assert.deepEqual(escrowTotals(rows, 'paper', new Date('2026-11-27')), expected)
  assert.deepEqual(escrowTotals([...rows].reverse(), 'paper', new Date('2026-11-27')), expected)
})
test('paper balances exclude live and failed payments', () => {
  const rows = [
    { type: 'deposit', amount: 1000, status: 'completed', payment_mode: 'live' },
    { type: 'deposit', amount: 500, status: 'failed', payment_mode: 'paper' },
  ]
  assert.equal(escrowTotals(rows, 'paper').escrow, 0)
  assert.equal(escrowTotals(rows, 'live').escrow, 1000)
})
