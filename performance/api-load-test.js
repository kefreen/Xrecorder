import http from 'k6/http';
import { check, sleep } from 'k6';
import { Rate, Trend } from 'k6/metrics';

const errorRate = new Rate('errors');
const apiDuration = new Trend('api_duration');

export const options = {
  stages: [
    { duration: '30s', target: 10 },  // Ramp up to 10 users
    { duration: '1m', target: 10 },   // Stay at 10 users
    { duration: '30s', target: 20 },  // Ramp up to 20 users
    { duration: '1m', target: 20 },   // Stay at 20 users
    { duration: '30s', target: 0 },   // Ramp down
  ],
  thresholds: {
    http_req_duration: ['p(95)<500'],  // 95% of requests under 500ms
    errors: ['rate<0.1'],              // Error rate under 10%
  },
};

const BASE_URL = __ENV.BASE_URL || 'http://localhost:8000';

export default function () {
  // Test health endpoint
  const healthRes = http.get(`${BASE_URL}/api/admin/health`);
  check(healthRes, {
    'health check status is 200': (r) => r.status === 200,
  });
  apiDuration.add(healthRes.timings.duration);
  errorRate.add(healthRes.status !== 200);

  sleep(0.5);

  // Test transcriptions list
  const listRes = http.get(`${BASE_URL}/api/transcriptions`);
  check(listRes, {
    'list status is 200': (r) => r.status === 200,
    'list returns items': (r) => {
      const body = JSON.parse(r.body);
      return body.items !== undefined;
    },
  });
  apiDuration.add(listRes.timings.duration);
  errorRate.add(listRes.status !== 200);

  sleep(0.5);

  // Test dashboard stats
  const dashRes = http.get(`${BASE_URL}/api/analytics/dashboard`);
  check(dashRes, {
    'dashboard status is 200': (r) => r.status === 200,
  });
  apiDuration.add(dashRes.timings.duration);
  errorRate.add(dashRes.status !== 200);

  sleep(1);
}
