import { readFileSync } from 'node:fs'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import assert from 'node:assert/strict'
import test from 'node:test'

import {
  formatNumber,
  formatPaymentDate,
} from '../../src/utils/analyticsFormatters.js'

const root = resolve(dirname(fileURLToPath(import.meta.url)), '../..')

function readComponent(relativePath) {
  return readFileSync(resolve(root, relativePath), 'utf8')
}

function normalizeSpaces(value) {
  return String(value).replace(/\s+/g, ' ')
}

test('analytics payment formatters render Russian values', () => {
  assert.equal(formatNumber(null), '0')
  assert.equal(normalizeSpaces(formatNumber(12345.678)), '12 345,68')
  assert.match(formatPaymentDate('2026-07-18'), /^18\s+\S+/)
})

test('dividends list keeps date and amount in stable columns', () => {
  const source = readComponent('src/components/analytics/DividendsSection.vue')

  assert.match(source, /grid-template-columns:\s*minmax\(0,\s*1fr\)\s+180px\s+160px;/)
  assert.match(source, /\.payment-name\s*{[\s\S]*text-overflow:\s*ellipsis;/)
  assert.match(source, /\.payment-amount\s*{[\s\S]*text-align:\s*right;/)
  assert.match(source, /@media\s*\(max-width:\s*720px\)/)
})

test('coupons list keeps date and amount in stable columns', () => {
  const source = readComponent('src/components/analytics/CouponsSection.vue')

  assert.match(source, /grid-template-columns:\s*minmax\(0,\s*1fr\)\s+180px\s+160px;/)
  assert.match(source, /\.payment-name\s*{[\s\S]*text-overflow:\s*ellipsis;/)
  assert.match(source, /\.payment-amount\s*{[\s\S]*text-align:\s*right;/)
  assert.match(source, /@media\s*\(max-width:\s*720px\)/)
})
