import http from 'k6/http'
import { sleep, fail } from 'k6'
import { Rate, Counter, Trend } from 'k6/metrics'

const read = new Trend('read_ms', true)
const errors = new Rate('server_error')
const denied = new Counter('expected_403')
const breach = new Rate('rbac_failure')
export const options = {
  vus: __ENV.MODE === 'ten' ? 10 : 1,
  duration: __ENV.MODE === 'ten' ? '60s' : '5s',
  summaryTrendStats: ['med', 'p(95)', 'p(99)', 'max'],
  thresholds: { read_ms: ['p(95)<500'], server_error: ['rate<0.01'],
    rbac_failure: ['rate==0'], http_req_failed: ['rate<0.01'] },
}
const base = 'http://api:8080/api'
export function setup() {
  const res = http.post(base + '/login', JSON.stringify({
    email: 'load@example.invalid', password: __ENV.LOAD_PASS
  }), { headers: { 'Content-Type': 'application/json' } })
  if (res.status !== 200) fail('Login failed')
  return res.json().access_token
}
export default function(token) {
  const headers = { Authorization: 'Bearer ' + token }
  const r = http.get(base + '/me', { headers })
  read.add(r.timings.duration)
  const a = http.get(base + '/admin/accounts', { headers, responseCallback: http.expectedStatuses(403) })
  errors.add(r.status >= 500)
  errors.add(a.status >= 500)
  breach.add(a.status !== 403)
  denied.add(a.status === 403 ? 1 : 0)
  sleep(1)
}
export function handleSummary(data) {
  const values = {}
  for (const n of ['read_ms', 'server_error', 'expected_403', 'rbac_failure','http_reqs','http_req_failed'])
    values[n] = data.metrics[n]?.values
  return { stdout: JSON.stringify(values) + '\n' }
}
