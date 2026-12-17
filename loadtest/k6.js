import http from 'k6/http';
import { check } from 'k6';

const baseUrl = __ENV.BASE_URL || 'http://localhost:8000';
const payload = JSON.stringify({
  tenure_months: 5,
  monthly_charges: 89.9,
  contract: 'month-to-month',
  internet_service: 'fiber',
  support_calls: 3,
});

export const options = {
  stages: [
    { duration: '1m', target: 20 },
    { duration: '1m', target: 60 },
    { duration: '1m', target: 0 },
  ],
  thresholds: {
    http_req_failed: ['rate<0.01'],
    'http_req_duration{endpoint:predict}': ['p(95)<300'],
  },
};

export default function () {
  const response = http.post(baseUrl + '/predict', payload, {
    headers: { 'Content-Type': 'application/json' },
    tags: { endpoint: 'predict' },
  });
  check(response, {
    'predict returns 200': (r) => r.status === 200,
    'response has probability': (r) => r.json('churn_probability') !== undefined,
  });
}
