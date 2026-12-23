import test from 'node:test'
import assert from 'node:assert/strict'
import { filterCases, formatTime } from '../src/records.ts'

test('search combines case-insensitive text and status without changing the input', () => {
  const rows = [
    { id: 'abc', name: 'Inbox', classification: 'Phishing', status: 'Closed' },
    { id: 'def', name: 'Inbox 2', classification: 'Other', status: 'Open' },
  ]
  assert.deepEqual(filterCases(rows, ' inbox ', 'Open'), [rows[1]])
  assert.deepEqual(filterCases(rows, 'PHISH', ''), [rows[0]])
  assert.deepEqual(filterCases(rows, 'ABC', ''), [rows[0]])
  assert.equal(rows.length, 2)
})

test('UTC preference respects the offset on the input timestamp', () => {
  assert.match(formatTime('2026-03-15T06:00:00+05:00', { time_zone: 'UTC' }), /01:00 UTC$/)
})
