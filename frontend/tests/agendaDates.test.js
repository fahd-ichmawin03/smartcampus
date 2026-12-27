import test from 'node:test'
import assert from 'node:assert/strict'
import { campusToday, moveMonth, onDay, periodFor, shift } from '../src/agendaDates.js'

test('La date du campus est indépendante du fuseau du navigateur', () => {
  assert.equal(campusToday(new Date('2026-01-10T23:30:00Z')), '2026-01-11')
})

test('Le mois couvre les années bissextiles et la semaine commence lundi', () => {
  const month = periodFor('2024-02-29', false)
  assert.equal(month.days.length, 29)
  assert.equal(month.end, '2024-03-01')
  const week = periodFor('2027-01-03', true)
  assert.equal(week.start, '2026-12-28')
  assert.equal(week.end, '2027-01-04')
  assert.equal(week.days.length, 7)
  assert.equal(moveMonth('2026-12-27', 1), '2027-01-27')
  assert.equal(moveMonth('2026-03-31', -1), '2026-02-28')
  assert.equal(shift('2026-12-01', 0, 1), '2027-01-01')
})

test('Minuit exclusif et chevauchement entre deux mois', () => {
  const item = { starts_at: '2026-01-31T22:00:00+01:00', ends_at: '2026-02-01T00:00:00+01:00' }
  const later = { ...item, ends_at: '2026-02-01T02:00:00+01:00' }
  assert.deepEqual(onDay([item, later], '2026-01-31'), [item, later])
  assert.deepEqual(onDay([item, later], '2026-02-01'), [later])
  assert.deepEqual(onDay([item, later], '2026-02-02'), [])
})
