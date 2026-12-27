// Calendar navigation uses date-only values. Never let the browser's local zone shift a day.
export function campusToday(now = new Date()) {
  return new Intl.DateTimeFormat('sv-SE', { timeZone: 'Africa/Casablanca' }).format(now)
}

export function labelFor(day, options = { weekday: 'long', day: 'numeric', month: 'long' }) {
  return new Date(day + 'T00:00:00Z').toLocaleDateString('fr-FR', { ...options, timeZone: 'UTC' })
}

export function shift(day, days, months = 0) {
  const date = new Date(day + 'T00:00:00Z')
  date.setUTCMonth(date.getUTCMonth() + months)
  date.setUTCDate(date.getUTCDate() + days)
  return date.toISOString().slice(0, 10)
}

export function moveMonth(day, direction) {
  const first = shift(day.slice(0, 7) + '-01', 0, direction)
  const last = shift(first, -1, 1)
  const target = first.slice(0, 8) + day.slice(-2)
  return target > last ? last : target
}

export function mondayOffset(day) {
  return (new Date(day + 'T00:00:00Z').getUTCDay() + 6) % 7
}

export function periodFor(day, weekly) {
  const start = weekly ? shift(day, -mondayOffset(day)) : day.slice(0, 7) + '-01'
  const end = weekly ? shift(start, 7) : shift(start, 0, 1)
  const days = []
  for (let current = start; current < end; current = shift(current, 1)) days.push(current)
  return { start, end, days }
}

// The API returns Casablanca timestamps with offsets. An event ending at midnight
// belongs to the preceding day only.
export function onDay(events, day) {
  return events.filter(item => item.starts_at.slice(0, 10) <= day && item.ends_at.slice(0, 16) > day + 'T00:00')
}
