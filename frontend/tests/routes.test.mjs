import test from 'node:test'
import assert from 'node:assert/strict'
import { pages, parseRoute } from '../src/routes.ts'

test('round trips every navigation destination', () => {
  for (const page of Object.keys(pages)) {
    assert.deepEqual(parseRoute('#/' + page), { page, id: '' })
  }
  assert.equal(parseRoute('#/phishing/abc-12').id, 'abc-12')
})

test('unknown routes and untrusted identifiers never become API paths', () => {
  for (const hash of ['', '#key=foo', '#/missing', '#/__proto__']) {
    assert.deepEqual(parseRoute(hash), { page: 'dashboard', id: '' })
  }
  assert.equal(parseRoute('#/phishing/%2e%2e').id, '')
})
