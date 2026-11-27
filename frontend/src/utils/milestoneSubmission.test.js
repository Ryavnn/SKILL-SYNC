import test from 'node:test'
import assert from 'node:assert/strict'
import { submissionBlockReason } from './milestoneSubmission.js'
const first = { id: 'first', order: 1, status: 'funded' }
const second = { id: 'second', order: 2, status: 'funded' }
const contract = { status: 'active', freelancerId: 'worker', milestones: [first, second] }
test('assigned freelancer may submit funded first milestone only on active contract', () => {
  assert.equal(submissionBlockReason(first, contract, 'worker'), null)
  assert.ok(submissionBlockReason(first, contract, 'other'))
  assert.ok(submissionBlockReason(first, { ...contract, status: 'pending_acceptance' }, 'worker'))
})
test('pending and submitted states explain funding and client review', () => {
  assert.match(submissionBlockReason({ ...first, status: 'pending' }, contract, 'worker'), /fund project escrow/)
  assert.match(submissionBlockReason({ ...first, status: 'submitted' }, contract, 'worker'), /Awaiting client review/)
})
test('later milestone waits until the previous milestone is approved or released', () => {
  assert.match(submissionBlockReason(second, contract, 'worker'), /previous milestone/)
  for (const status of ['approved', 'released']) {
    assert.equal(submissionBlockReason(second, { ...contract, milestones: [{ ...first, status }, second] }, 'worker'), null)
  }
})
