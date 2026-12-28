import test from 'node:test'
import assert from 'node:assert/strict'
import { moveMonth, periodFor } from '../src/agendaDates.js'

test('février conserve le dernier jour valide', () => {
  assert.equal(moveMonth('2024-01-31', 1), '2024-02-29')
  assert.equal(moveMonth('2025-03-31', -1), '2025-02-28')
})
test('la semaine commence le lundi, même à cheval sur deux années', () => {
  const week = periodFor('2025-01-01', true)
  assert.equal(week.start, '2024-12-30')
  assert.equal(week.end, '2025-01-06')
  assert.equal(week.days.length, 7)
})
