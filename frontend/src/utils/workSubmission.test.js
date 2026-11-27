import test from 'node:test'
import assert from 'node:assert/strict'
import { validWorkLink, validateWorkSubmission } from './workSubmission.js'

test('requires deliverables and accepts each supported input independently', () => {
  assert.ok(validateWorkSubmission('  ', [''], []))
  assert.equal(validateWorkSubmission('Review instructions', [], []), '')
  assert.equal(validateWorkSubmission('', ['https://example.com/work'], []), '')
  assert.equal(validateWorkSubmission('', [], [{ name: 'work.zip', size: 100 }]), '')
})
test('rejects executable links, credentials and malformed or oversized submissions', () => {
  for (const link of ['javascript:alert(1)', 'file:///work', 'not-a-url', 'https://user:password@example.com']) assert.equal(validWorkLink(link), false)
  assert.ok(validateWorkSubmission('', ['javascript:alert(1)'], []))
  assert.ok(validateWorkSubmission('a'.repeat(10001), [], []))
  assert.ok(validateWorkSubmission('', Array(11).fill('https://example.com'), []))
})
test('enforces attachment count, nonempty files, extension and exact size boundary', () => {
  assert.equal(validateWorkSubmission('', [], [{name:'work.PDF',size:10*1024*1024}]), '')
  for (const file of [{name:'work.pdf',size:10*1024*1024+1},{name:'work.txt',size:0},{name:'work.exe',size:1},{name:'work.svg',size:1}]) assert.ok(validateWorkSubmission('', [], [file]))
  assert.ok(validateWorkSubmission('', [], Array(6).fill({name:'work.pdf',size:1})))
})
